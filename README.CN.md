# Simple Minecraft Mappings Viewer
简易的 Minecraft 映射表浏览工具

这坨屎可以观察 Minecraft 的原始混淆名、Forge TSRG 混淆名、官方混淆映射名之间的关系，并支持简单的搜索功能

使用它你需要自己下载 Minecraft 的 client.jar, client_mappings.txt（均可以在 client.json 中找到），Forge 的 TSRG 映射表是可选的（在 Forge 的 MCPConfig 仓库可以找到）

界面语言只有英语，都是简单的单词（作者英语水平一坨），这都看不懂就别用，我也懒得搞多语言支持

使用方法：(Windows)
```batch
:: 你需要先克隆此项目并切换工作目录到项目根文件夹
py -3.12 -m pip install -r requirements.txt
py -3.12 main.py
:: 然后在打开的 UI 里选择对应的文件
```

test 目录下的那些文件仅用于测试本程序是否正常运行，来源为官方渠道，不准用于二次分发等违法某些 EULA 的行为

我不管你拿这玩意用来干什么，逆向工程也好外挂开发也好，既不关我事我也不会管，如果造成什么法律责任自己承担

开发时使用 CPython 3.12 作为运行时，别的版本不知道能不能运行，我没试过，但改一下应该问题不大