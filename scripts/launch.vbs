' QuantCore 开机自启脚本
' 启动Flask服务器（通过bat保证环境变量），无窗口运行

Dim shell
Set shell = CreateObject("WScript.Shell")

' 等待桌面加载
WScript.Sleep 3000

' 启动量化服务器
shell.Run "D:\QuantCore\scripts\start_server.bat", 0, False
