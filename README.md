# EnchantmentFinder

EnchantmentFinder is a Windows application for automating Minecraft villager enchantment trades. It scans two configured enchantment-book locations, reads the enchantment names using OCR, and stops when one of your target enchantments is found.

## Features

- Automatically scans two enchantment-book locations
- Recognizes enchantment names using Tesseract OCR and a Minecraft-specific OCR model
- Checks for the yellow enchantment text before running OCR to avoid unnecessary processing
- Configurable mouse positions and detection regions
- Global keyboard shortcuts for controlling the scanning process

## Download

Download the latest release from the [GitHub Releases](https://github.com/Kibo74/EnchantmentFinder/releases) page.

1. Download the Windows ZIP archive.
2. Extract the **entire ZIP archive** to a folder.
3. Run `EnchantmentFinder.exe`.

Do not move the executable out of its extracted folder. The application requires the bundled files and folders alongside it.

## Minecraft setup

Before using EnchantmentFinder, configure Minecraft and the detection regions.

### 1. Prepare Minecraft

- Launch **Minecraft Java Edition**.
- Set Minecraft to **windowed mode**. It can me maximized, but fullscreen mode is not supported by the region-selection workflow.
- Arrange the game window so that the enchantment trade interface is visible and can be selected.
- Make sure the game is running at the resolution and window position you intend to use.

**Important:** Before starting the scanning process, click inside the Minecraft window to make sure it is focused. EnchantmentFinder sends mouse and keyboard input to Minecraft, so the game must be the active window.

### 2. Configure the trade cycling key

- EnchantmentFinder uses the Minecraft keybind for cycling villager trades when searching for enchantments.
- By default, this key is set to C.
- Make sure Minecraft's Cycle Trades keybind is assigned to C:
- Open Minecraft's Options → Controls → Key Binds.
- Find the Cycle Trades keybind.
- Set it to C if it isn't already.
- Using a different key: You can change the key EnchantmentFinder presses by editing roll_key in the application's config/settings.json file. Make sure the configured key matches Minecraft's Cycle Trades keybind.
- For example, to use V instead:
- "roll_key": "v"
- Save the settings and restart the application if it is already running.

### 3. Configure the mouse positions

EnchantmentFinder uses two mouse positions, one for each enchantment-book trade.

Set the first and second positions so that the mouse hovers over the corresponding trade slot and displays its enchantment information.

<!-- IMAGE: docs/images/mouse-positions.png -->
![Mouse position setup](docs/images/mouse-positions.png)

### 4. Select the text detection regions

For each trade, click the [First/Second enchantment - Text] Select button, it will automatically go to the saved mouse position
and enter "screenshot mode", 

then select a text region that covers the enchantment name displayed when hovering over the book.

The text region should include the complete enchantment name and its level.
You can leave a bit of extra space for the longer enchantment names.

<!-- IMAGE: docs/images/text-region.png -->
![Text detection region](docs/images/text-region.png)

### 5. Select the pixel detection regions

The pixel region is used as a quick check before OCR is performed.

**Select the yellow text of the enchanted book's enchantment name.** The region should cover a small part of the yellow enchantment text, not the book icon or the surrounding interface.

When the expected yellow text is detected, EnchantmentFinder proceeds to capture the larger text region and recognize the enchantment.

<!-- IMAGE: docs/images/pixel-region.png -->
![Pixel detection region covering the yellow enchantment text](docs/images/pixel-region.png)

Repeat the position, text-region, and pixel-region setup for both trades.

### 6. Verify your regions

Use the application's preview functionality to check that the selected regions cover the correct parts of the Minecraft interface.

If the regions do not line up with the enchantment text, select them again.

**Note:** Keep the Minecraft window at the same size and position after configuring the regions. If you move or resize it, you may need to configure the positions and regions again.

## Controls

| Key            | Action                     |
|----------------|----------------------------|
| `F8`           | Start scanning             |
| `F9`           | Pause / resume scanning    |
| `F10`          | Stop scanning              |
| `Ctrl+Shift+1` | First enchantment - Text   |
| `Ctrl+Shift+2` | First enchantment - Pixel  |
| `Ctrl+Shift+3` | Second enchantment - Text  |
| `Ctrl+Shift+4` | Second enchantment - Pixel |


Make sure Minecraft is focused before starting the scan.

## How detection works

EnchantmentFinder checks the configured pixel region first. If the expected yellow text color is detected, it captures the corresponding text region and runs OCR using the Minecraft-specific recognition model.

The recognized enchantment is compared against the configured target enchantments. When a target is found, scanning stops.

## Troubleshooting

**The application does not detect an enchantment**
- Check that the mouse position hovers over the correct book.
- Make sure the text region includes the entire enchantment name.
- Make sure the pixel region covers the yellow enchantment text.
- Check that Minecraft has not been moved or resized since configuring the regions.

**The application does not control Minecraft**
- Click inside the Minecraft window before starting.
- Make sure Minecraft is running in windowed mode.
- Check that the configured mouse positions are correct.

**OCR recognizes the wrong text**
- Re-select the text region so it tightly covers the enchantment name.
- Make sure the text is visible and not obstructed by another interface element.

**The application does not start**
- Make sure you extracted the entire release ZIP archive.
- Do not run the executable from inside the ZIP preview.
- Keep the `_internal`, `config`, and `resource` folders together with the executable.

## Building from source

### Requirements

- Windows
- Python 3.14
- Git

### Setup

Clone the repository:

```powershell
git clone https://github.com/Kibo74/EnchantmentFinder.git
cd EnchantmentFinder
```

Create and activate a virtual environment:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

Run the application:

```powershell
python main.py
```

### Build the executable

```powershell
python -m PyInstaller --noconfirm --clean --onedir --windowed --name EnchantmentFinder --icon "assets/icon.ico" --add-data "assets/icon.ico;assets" --add-data "resource/tesseract;resource/tesseract" --add-data "config/settings.json;config" main.py
```

The packaged application will be created in:

```text
dist/EnchantmentFinder/
```

Distribute the entire `EnchantmentFinder` folder, not just the executable.

## Acknowledgements

- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract)
- [Minecraft OCR model](https://github.com/xHayden/Minecraft-OCR)

