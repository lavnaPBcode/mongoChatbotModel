import sys
sys.path.insert(0, r'C:\Users\ADMIN\Desktop\testing\Testing_Bot\mongoChatbotModel')
from rag.services import structured_query
print('Import OK')
print('try_current_user_work:', hasattr(structured_query, 'try_current_user_work'))