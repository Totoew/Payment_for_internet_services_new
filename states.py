from aiogram.fsm.state import State, StatesGroup

class UserStates(StatesGroup):
    choosing_device = State()
    choosing_months = State()
    showing_payment = State()
    waiting_screenshot = State()

class AdminStates(StatesGroup):
    sending_vpn_data = State()
    deleting_order = State()          
    adding_order_username = State()   
    adding_order_device = State()     
    adding_order_months = State()     
    adding_order_date = State()       
    adding_order_expire = State()     

class BroadcastStates(StatesGroup):  
    choosing_type = State()
    waiting_user_id = State()
    waiting_content = State()
    confirming = State()