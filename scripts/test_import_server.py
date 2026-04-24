"""Debug import server"""
import sys, os
sys.path.insert(0, r'D:\QuantCore')
os.environ['DEEPSEEK_API_KEY'] = 'sk-d204b74f8fbf47f5b18b629c1104f89c'
os.environ['TUSHARE_TOKEN'] = 'c63c290ad223c89fbd96d8957533e038b0c4e8daf44e5ba86fc426fd'
os.environ['AUTO_PAPER_LEDGER'] = 'false'
import traceback
try:
    import server
except Exception as e:
    traceback.print_exc()
    input("Press Enter")
