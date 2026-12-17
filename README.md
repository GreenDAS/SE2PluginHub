# SE2 Plugin Hub

A small window that builds the Steam launch option for loading several Space Engineers 2 plugins at once. You tick the plugins you want, press Copy, and paste the line into Steam. Made by GreenDAS.

## ⚠ Read this first: be careful

Hey, be careful with this. Don't be stupid about it.

- **If you don't trust this, don't install it.** The hub is a Python script that runs on your PC, and the plugins it loads are unsigned code with full access to your PC.
- **If someone sends you this file, don't just blindly run it.** A copy passed around on Discord, a forum or a random download site can have anything added to it.
- **If you're going to get it, get it from here.** This repo (github.com/GreenDAS/SE2PluginHub) is my own developed copy, and its [Releases page](https://github.com/GreenDAS/SE2PluginHub/releases) is the only place I publish it. Don't take a secondhand copy off the internet.
- Each release lists the SHA256 of its zip. If yours doesn't match, don't run it. In PowerShell: `Get-FileHash .\SE2PluginHub.zip`
- The whole hub is one plain-text file (PluginHub.pyw). You can open it in Notepad and read it before you run it.

## Download

Get **SE2PluginHub.zip** from the latest release: https://github.com/GreenDAS/SE2PluginHub/releases/latest/download/SE2PluginHub.zip

You don't need the source code files. The zip has everything.

## What you need

Python 3 (free): https://www.python.org/downloads/ . When installing, tick "Add python.exe to PATH". Nothing else is needed.

## Setting it up

Unzip the hub into the folder that holds your plugin folders, and unzip each plugin into its own folder next to it:

```
My SE2 Plugins\
    PluginHub.cmd                 <- double-click this to open the hub
    PluginHub.pyw
    README.txt
    exclude.txt
    GreensUtil\GreensUtil.dll
    GimmeThrustMP\GimmeThrustMP.dll   (+ 0Harmony.dll)
```

## Using it

1. Double-click PluginHub.cmd.
2. Tick the plugins you want. Use "All" / "None" for a whole section.
3. Press "Copy" next to the line for the game you are starting:
   - **Main game**: the normal Space Engineers 2 on Steam.
   - **Playtest**: the separate multiplayer playtest app. Plugins whose name ends in MP, or anything inside a folder called "Multiplayer", go here.
4. In Steam: right-click the game > Properties > General > Launch Options, paste, and close the window. Start the game as normal.

Inside each section, plugins are grouped by the game version they were built for (from the built-for.txt in their release zip). To stop using plugins, clear the Launch Options box in Steam.

## Load order (priority numbers)

The game loads plugins left to right in the launch line, so the order matters when one plugin needs another. Each plugin has a number box next to it, from 0 to 256: **the lower the number, the earlier it loads**. 0 loads first, 256 loads last, and plugins with the same number go in A-Z order. Type a number or use the arrows; the launch lines update straight away. Press Rescan to re-sort the list itself.

GreensUtil.dll, the shared helper my other plugins need, starts at 0 so it always loads first. Every other plugin starts at 128. Your numbers are remembered.

## The exclude list (exclude.txt)

Some DLLs sit next to plugins but are not plugins (for example 0Harmony.dll). exclude.txt lists them so they never end up in the launch line. Press "Edit exclude list" to open it. One name per line, `*` and `?` wildcards, a line ending in `/` is a folder that is never searched. Delete the file to get the default list back.

## Troubleshooting

- A plugin doesn't show up: check it is a .dll inside the folder shown at the top, that exclude.txt doesn't match it, and that it is not inside a folder starting with _ or named obj.
- Something that isn't a plugin shows up: add its name to exclude.txt.
- A path with a ; in it can't work in the launch line. Rename that folder.

## Licence

MIT, see LICENSE. Space Engineers 2 is made by Keen Software House; this hub is a fan-made tool and not made or supported by Keen.
