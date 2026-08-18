import os
import pcbnew
import wx
import math

class ConfigDialog(wx.Dialog):
    """Custom Dialog to request Margins and Corner selections."""
    def __init__(self, parent):
        style = wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        super().__init__(parent, title="Negative Silk Settings", style=style)

        panel = wx.Panel(self)
        vbox = wx.BoxSizer(wx.VERTICAL)

        # --- Warning Text ---
        self.warning_text = wx.StaticText(panel, label="Warning! Text will be converted to filled zones on the silkscreen layer.")
        self.warning_text.SetForegroundColour(wx.Colour(255, 100, 0))  # Orange
        vbox.Add(self.warning_text, 0, wx.EXPAND | wx.ALL, 10)

        # --- 1. Margin Settings ---
        box_margins = wx.StaticBoxSizer(wx.VERTICAL, panel, "Margins (mm)")
        grid = wx.FlexGridSizer(2, 2, 5, 10)

        self.txt_x = wx.TextCtrl(panel, value="0.3", size=(80, -1))
        self.txt_y = wx.TextCtrl(panel, value="0.3", size=(80, -1))

        grid.Add(wx.StaticText(panel, label="Horizontal (X):"), 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self.txt_x, 0, wx.EXPAND)
        grid.Add(wx.StaticText(panel, label="Vertical (Y):"), 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self.txt_y, 0, wx.EXPAND)

        box_margins.Add(grid, 1, wx.EXPAND | wx.ALL, 5)
        vbox.Add(box_margins, 0, wx.EXPAND | wx.ALL, 10)

        # --- 2. Corner Selection ---
        box_corners = wx.StaticBoxSizer(wx.VERTICAL, panel, "Corners to Round")
        self.chk_corners = wx.CheckListBox(panel, choices=["Top Left", "Top Right", "Bottom Right", "Bottom Left"])
        self.chk_corners.SetCheckedItems([0, 2, 3])

        box_corners.Add(self.chk_corners, 1, wx.EXPAND | wx.ALL, 5)
        vbox.Add(box_corners, 1, wx.EXPAND | wx.ALL, 10)

        # --- 3. Buttons ---
        btns = self.CreateButtonSizer(wx.OK | wx.CANCEL)
        vbox.Add(btns, 0, wx.ALIGN_CENTER | wx.BOTTOM, 10)

        panel.SetSizer(vbox)

        # Store panel reference for resize event
        self.panel = panel

        # Main Sizer
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(panel, 1, wx.EXPAND)
        self.SetSizer(sizer)

        # Set initial size
        self.SetSize(400, 400)

        # Initial wrap
        self.wrap_warning_text()

        # Bind resize event
        self.Bind(wx.EVT_SIZE, self.on_resize)

        self.CenterOnScreen()

    def wrap_warning_text(self):
        """Wrap the warning text based on available width"""
        width = self.GetClientSize().GetWidth() - 40  # Account for margins and padding
        if width > 50:  # Minimum reasonable width
            self.warning_text.SetLabel("Warning! Text will be converted to filled zones on the silkscreen layer.")
            self.warning_text.Wrap(width)
            self.Layout()

    def on_resize(self, event):
        """Handle dialog resize to rewrap text"""
        wx.CallAfter(self.wrap_warning_text)  # Delay to ensure size is updated
        event.Skip()

    def GetValues(self):
        """Returns (margin_x, margin_y, [selected_indices])"""
        try:
            x = float(self.txt_x.GetValue())
        except ValueError:
            x = 0.3

        try:
            y = float(self.txt_y.GetValue())
        except ValueError:
            y = 0.3

        return x, y, self.chk_corners.GetCheckedItems()


class NegativeSilkscreenPlugin(pcbnew.ActionPlugin):
    def defaults(self):
        self.name = "Leafy Text"
        self.category = "Modify"
        self.description = "Convert text (including Ref Des) to negative silkscreen zones."
        self.show_toolbar_button = True
        self.icon_file_name = os.path.join(os.path.dirname(__file__), "icon.png")

    def Run(self):
        board = pcbnew.GetBoard()

        valid_items = []      # Standalone text items ready to process
        ref_desig_items = []  # Footprint fields that need conversion

        # --- 1. Robust Item Collection ---

        # A. Try standard selection for Standalone Text (PCB_TEXT)
        # We iterate by index with try/except to bypass the broken 'PCB_FIELD' Cast
        selection_tool = pcbnew.GetCurrentSelection()
        for i in range(len(selection_tool)):
            try:
                item = selection_tool[i]
                if item.GetClass() == "PCB_TEXT":
                    # FIX: Explicitly Cast only safe PCB_TEXT items
                    valid_items.append(item.Cast())
            except Exception as e:
                # If Cast fails or other error, skip silently
                pass

        # B. Robust Scan for Footprint Fields (RefDes / Value)
        # Since GetCurrentSelection crashes on fields in KiCad 9.0, we check
        # footprints manually to see if their fields are selected.
        for fp in board.GetFootprints():
            # Check Reference
            if fp.Reference().IsSelected():
                ref_desig_items.append(fp.Reference())

            # Check Value
            if fp.Value().IsSelected():
                ref_desig_items.append(fp.Value())

            # Check other User Fields
            try:
                for field in fp.GetFields():
                    if field.IsSelected():
                        # Avoid duplicates if Ref/Val were already added
                        is_duplicate = False
                        for existing in ref_desig_items:
                            # Compare text/pos to be safe
                            if field.GetText() == existing.GetText() and \
                               field.GetPosition() == existing.GetPosition():
                                is_duplicate = True
                                break
                        if not is_duplicate:
                            ref_desig_items.append(field)
            except:
                pass

        # --- 2. Logic to Handle Fields ---
        if ref_desig_items:
            msg = (f"Found {len(ref_desig_items)} footprint field(s) (e.g., RefDes).\n\n"
                   "Do you want to convert them?\n\n"
                   "This will:\n"
                   "1. HIDE the original field.\n"
                   "2. Create a negative zone copy in its place.")

            if wx.MessageBox(msg, "Convert Fields?", wx.YES_NO | wx.ICON_QUESTION) == wx.YES:
                for field in ref_desig_items:
                    # Convert field to standalone text
                    temp_text = self.convert_field_to_text(board, field)
                    if temp_text:
                        valid_items.append(temp_text)
                        # Hide the original footprint field
                        field.SetVisible(False)

        if not valid_items:
            wx.MessageBox("No valid text items selected.\n\n(Note: If selecting Reference Designators, ensure the Footprint text itself is selected, not just the footprint parent).",
                          "No Selection", wx.OK | wx.ICON_WARNING)
            return

        # --- 3. Get User Input ---
        margin_x_mm, margin_y_mm, rounded_indices = self.show_config_dialog()
        if margin_x_mm is None:
            return

        # --- 4. Process Items ---
        pad_x = pcbnew.FromMM(margin_x_mm)
        pad_y = pcbnew.FromMM(margin_y_mm)
        RADIUS_RATIO = 0.50

        items_to_remove = []
        zones_created = 0

        for item in valid_items:
            try:
                success = self.create_negative_zone(board, item, pad_x, pad_y, RADIUS_RATIO, rounded_indices)
                if success:
                    items_to_remove.append(item)
                    zones_created += 1
            except Exception as e:
                wx.MessageBox(f"Error processing item: {e}", "Error", wx.OK | wx.ICON_ERROR)
                import traceback
                traceback.print_exc()

        # --- 5. Cleanup ---
        for item in items_to_remove:
            board.Remove(item)

        pcbnew.Refresh()

    def convert_field_to_text(self, board, field_item):
        """Creates a standalone PCB_TEXT object with properties copied from a PCB_FIELD."""
        try:
            new_text = pcbnew.PCB_TEXT(board)

            # Use GetShownText() if available (KiCad 7/8/9) to get resolved variable values
            try:
                txt = field_item.GetShownText()
            except:
                txt = field_item.GetText()

            new_text.SetText(txt)
            new_text.SetPosition(field_item.GetPosition())
            new_text.SetLayer(field_item.GetLayer())

            # Copy Geometry Attributes
            new_text.SetTextSize(field_item.GetTextSize())
            new_text.SetTextThickness(field_item.GetTextThickness())
            new_text.SetTextAngle(field_item.GetTextAngle())

            # Copy Style Attributes
            new_text.SetItalic(field_item.IsItalic())
            new_text.SetBold(field_item.IsBold())
            new_text.SetMirrored(field_item.IsMirrored())
            new_text.SetHorizJustify(field_item.GetHorizJustify())
            new_text.SetVertJustify(field_item.GetVertJustify())

            try:
                new_text.SetFont(field_item.GetFont())
            except:
                pass

            board.Add(new_text)
            return new_text

        except Exception as e:
            wx.MessageBox(f"Error converting field: {e}")
            return None

    def show_config_dialog(self):
        """Safely show dialog and return values."""
        dlg = ConfigDialog(None)

        try:
            result = dlg.ShowModal()
            if result == wx.ID_OK:
                values = dlg.GetValues()
                return values
            else:
                return None, None, None
        except Exception as e:
            wx.MessageBox(f"Dialog error: {e}", "Error", wx.OK | wx.ICON_ERROR)
            return None, None, None
        finally:
            if dlg:
                dlg.Destroy()
            wx.MilliSleep(100)

    def create_negative_zone(self, board, item, pad_x, pad_y, r_ratio, rounded_indices):
        """Create a filled zone instead of a PCB_SHAPE"""
        # 1. Convert Text to Polygon
        text_poly = pcbnew.SHAPE_POLY_SET()
        item.TransformTextToPolySet(text_poly, 0, pcbnew.FromMM(0.01), pcbnew.ERROR_INSIDE)

        # 2. Get Bounding Box
        bbox = text_poly.BBox()
        bbox.Inflate(pad_x, pad_y)

        min_x = bbox.GetX()
        min_y = bbox.GetY()
        max_x = bbox.GetRight()
        max_y = bbox.GetBottom()

        mid_x = int((min_x + max_x) / 2)

        w = bbox.GetWidth()
        h = bbox.GetHeight()
        radius = int(min(w, h) * r_ratio)

        # 3. Construct the Background Polygon
        bg_poly = pcbnew.SHAPE_POLY_SET()
        bg_poly.NewOutline()

        bg_poly.Append(mid_x, min_y)

        # -- Top Right Corner (Index 1) --
        if 1 in rounded_indices:
            bg_poly.Append(max_x - radius, min_y)
            self.append_arc(bg_poly, max_x - radius, min_y + radius, radius, 270, 360)
        else:
            bg_poly.Append(max_x, min_y)

        # -- Bottom Right Corner (Index 2) --
        if 2 in rounded_indices:
            bg_poly.Append(max_x, max_y - radius)
            self.append_arc(bg_poly, max_x - radius, max_y - radius, radius, 0, 90)
        else:
            bg_poly.Append(max_x, max_y)

        # -- Bottom Left Corner (Index 3) --
        if 3 in rounded_indices:
            bg_poly.Append(min_x + radius, max_y)
            self.append_arc(bg_poly, min_x + radius, max_y - radius, radius, 90, 180)
        else:
            bg_poly.Append(min_x, max_y)

        # -- Top Left Corner (Index 0) --
        if 0 in rounded_indices:
            bg_poly.Append(min_x, min_y + radius)
            self.append_arc(bg_poly, min_x + radius, min_y + radius, radius, 180, 270)
        else:
            bg_poly.Append(min_x, min_y)

        bg_poly.Append(mid_x, min_y)

        # 4. Boolean Subtract
        bg_poly.BooleanSubtract(text_poly)

        # 5. Create as a ZONE
        zone = pcbnew.ZONE(board)
        zone.SetLayer(item.GetLayer())

        # Set zone properties.
        # NOTE: each flag is set in its own try/except. Several of these calls
        # were previously bundled into one try block, so a single AttributeError
        # (e.g. from a renamed method) silently skipped every flag after it.
        try:
            zone.SetIsRuleArea(False)
        except:
            pass

        try:
            # KiCad 9/10 renamed this from SetDoNotAllowCopperPour().
            zone.SetDoNotAllowZoneFills(False)
        except:
            try:
                zone.SetDoNotAllowCopperPour(False)
            except:
                pass

        try:
            zone.SetDoNotAllowFootprints(False)
        except:
            pass

        try:
            zone.SetDoNotAllowPads(False)
        except:
            pass

        try:
            zone.SetDoNotAllowTracks(False)
        except:
            pass

        try:
            zone.SetDoNotAllowVias(False)
        except:
            pass

        try:
            # KiCad 9/10 renamed this from SetPriority().
            zone.SetAssignedPriority(0)
        except:
            try:
                zone.SetPriority(0)
            except:
                pass

        try:
            zone.SetIsFilled(True)
        except:
            pass

        # Critical: Set minimum width to 0
        try:
            zone.SetMinThickness(0)
        except:
            try:
                zone.SetMinWidth(0)
            except:
                pass

        try:
            zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        except:
            try:
                zone.SetPadConnection(pcbnew.PAD_ZONE_CONN_FULL)
            except:
                pass

        try:
            # KiCad 9/10 renamed this from SetZoneClearance()/SetClearance().
            # Those old names don't exist on ZONE, so this call previously
            # always failed and the zone kept the board's default clearance
            # instead of 0 - leaving gaps around the knocked-out text.
            zone.SetLocalClearance(0)
        except:
            try:
                zone.SetZoneClearance(0)
            except:
                try:
                    zone.SetClearance(0)
                except:
                    pass

        # Set the outline
        zone.Outline().RemoveAllContours()
        zone.Outline().Append(bg_poly)

        board.Add(zone)

        # Fill the zone
        try:
            filler = pcbnew.ZONE_FILLER(board)
            filler.Fill([zone])
        except:
            pass

        return True

    def append_arc(self, poly, cx, cy, radius, start_deg, end_deg, step_deg=5):
        n_steps = int(abs(end_deg - start_deg) / step_deg)
        if n_steps < 1: n_steps = 1

        for i in range(n_steps + 1):
            deg = start_deg + (end_deg - start_deg) * (i / n_steps)
            rad = math.radians(deg)
            x = cx + radius * math.cos(rad)
            y = cy + radius * math.sin(rad)
            poly.Append(int(x), int(y))

NegativeSilkscreenPlugin().register()
