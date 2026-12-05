# Using the desktop

Click the Waybar gear to open Settings. If the bar is hidden, press **Super+R** and search for **Settings**. The **Shortcuts** page lists the key and mouse bindings registered in the running Hyprland session. Search by action, key or submap to see what your configuration actually uses.

## Windows and workspaces

| To do this | Default control |
|---|---|
| Open a terminal, file manager or launcher | **Super+Return**, **Super+E**, **Super+R** |
| Switch workspace or send a window there | **Super+1–0**, or hold **Shift** as well to move the window |
| Open the window menu | Hold **Super** and right-click a window. Choose **Float window** or **Tile window**, or open **Opacity…** for 10–100% in 10% steps. Floating windows also offer centering, pinning, raising and lowering. Click outside or press **Escape** to dismiss either menu. |
| Float a window | **Super+Shift+C**. Drag a border or corner to resize, or hold **Super** and right-drag inside the window. |
| Change layout | **Super+M** for master, **Super+D** for dwindle |
| Recall something you copied | **Super+V**, select an item and press **Enter** |
| Lock the screen | **Super+Escape** |

## Appearance and power

- **Appearance → Desktop** selects a theme and Waybar edge. **Restore previous theme** switches back. Hover over the gear to reveal the tray and power menu.
- **Appearance → Wallpaper** accepts a single image or a folder to rotate through. The undo button restores the theme’s artwork. For a rotating folder, left-click the clock for the next image or right-click for the previous one.
- **Appearance → Live wallpaper** lets you choose a local video and switch playback on or off. The video fills each monitor, cropping the edges when the aspect ratios differ. Choosing another video during playback replaces it immediately. Turning playback off reveals the static wallpaper. Settings remembers the file across logins. Playback continues when you close Settings and starts off at the next login.
- **Display → Idle timers** sets the minutes since your last activity for locking, turning off the display and suspending. The defaults are **5, 10 and 11 minutes**. **Keep awake** pauses idle actions for this session and stays active when you close Settings. If you manage Hypridle as a separate service, restart it after changing timers.
- **Display → Lock screen** applies changes on the next lock. **Theme wallpaper** follows the selected theme. **Same as desktop wallpaper** uses each monitor’s current static Wpaperd image, including the last static image during video playback. **Desktop screenshot** includes visible windows. **Custom image** opens a file picker the first time. Use **Choose lock screen image** to replace it. Settings keeps an independent copy and remembers it when you switch modes or themes.
- **Display → Night light** sets the night profile’s color temperature from **1000 to 6500 K**. Lower values are warmer. The default is **3000 K**. Adjusting it updates a running project-launched Hyprsunset. With night light off, it saves the temperature for the next time you enable it. The login switch controls whether Hyprsunset starts in future sessions.
- Click the **bell beside the clock** or press **Super+N** to open the notification center. On a vertical bar, the bell sits below the time. Hover over it for the notification count. With Waybar on the top edge, the panel opens just below the clock. Press **Escape** to close it. In Settings, **Sound & notifications** also opens the center and controls volume, microphone mute and Do Not Disturb.

SwayNC shows the actions each application provides directly on its notification. For example, a file transfer can offer **Open folder**, and a message can offer **Mark as read** or an inline reply field. Click an action to send that choice to the app. Informational notifications can simply expire. Open the center to revisit notifications that timed out or arrived during Do Not Disturb.

## Capture the screen

Open **Settings → Display → Screenshots** to take a screenshot or change **Save screenshots to**. The folder defaults to `~/Pictures/` and also applies to keyboard shortcuts. Settings hides during capture and returns afterward.

| Screenshot action | Shortcut |
|---|---|
| Save the full desktop as a PNG | **Print** |
| Save a selected region and copy it to the clipboard | **Super+Print** |
| Copy a selected region to the clipboard only | **Super+Shift+S** |

Press **Escape** to cancel a region selection.

For video, open **Display → Screen recording**. Choose the save folder and optional audio, then select the capture area.

| Area | What you record |
|---|---|
| This monitor | The monitor containing Settings, including workspace switches |
| Select a region | A rectangle you draw on one monitor |
| Choose a workspace or window | The workspace or window you select in Hyprland’s sharing dialog. A workspace recording follows that workspace when you switch away. |

Click **Start recording**. You can close Settings during capture. Reopen it and click **Stop recording** to finish the MP4 and see its path. The default destination is your XDG Videos folder, falling back to `~/Videos`.
