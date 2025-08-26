[中文](https://github.com/mc-124/simple-minecraft-mappings-viewer/blob/main/README.CN.md)

# Simple Minecraft Mappings Viewer
A lightweight tool for viewing Minecraft mapping relations  

This shit allows you to observe relationships between Minecraft’s original obfuscated names, Forge TSRG mappings, and official deobfuscation mappings. It also supports basic search functionality.  

To use it, you need to download the Minecraft client.jar, client_mappings.txt (both can be found in client.json), and Forge's TSRG mapping table is optional (available in Forge's MCPConfig github repository)

The UI is only in English (and the author’s English is a pile of crap). If you can’t understand it, don’t use it. I can’t be bothered to add multi-language support.  

How to use (Windows):
```batch  
:: Clone this repo and navigate to the project root directory first  
py -3.12 -m pip install -r requirements.txt  
py -3.12 main.py  
:: Then select the corresponding files in the opened UI  
```

The files in the test directory are only for testing whether this program works correctly. They are from official sources and shall not be used for redistribution or any activities that may violate certain EULAs.  

I don’t care what you do with this tool—reverse engineering, cheat development, whatever. It’s none of my business, and I won’t be responsible. You bear all legal consequences yourself.  

Developed using CPython 3.12. Other versions may or may not work—I haven’t tested them, but some tweaks should probably make it run.