from pymongo import MongoClient
import pprint

client = MongoClient("mongodb://localhost:27017/")
db = client.bookstore
users_collection = db.users

print("--- Sample User Document ---")
user = users_collection.find_one()
if user:
    pprint.pprint(user)
    # Check password type
    print(f"\nPassword Type: {type(user.get('password'))}")
else:
    print("No users found in database.")
