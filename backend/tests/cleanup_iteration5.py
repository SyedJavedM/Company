"""Cleanup for iteration 5 storage testing: TEST_ leads, TEST_ file rows, restore cover_image."""
from dotenv import dotenv_values
from pymongo import MongoClient

e = dotenv_values("/app/backend/.env")
db = MongoClient(e["MONGO_URL"])[e["DB_NAME"]]

RESTORE_COVER = ("cloud-computing-internship",
                 "https://images.unsplash.com/photo-1744868562210-fffb7fa882d9?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDk1ODB8MHwxfHNlYXJjaHwxfHxjbG91ZCUyMHNlcnZlciUyMHJvb218ZW58MHx8fHwxNzg4MTU3NDI5fDA&ixlib=rb-4.1.0&q=85")

slug, url = RESTORE_COVER
r = db.internships.update_one({"slug": slug}, {"$set": {"cover_image": url}})
print("restored cover_image:", r.modified_count)

TEST_RE = {"$regex": "^TEST", "$options": "i"}
for coll, field in [("applications", "name"), ("project_inquiries", "name"),
                    ("contact_messages", "name"), ("institution_inquiries", "institution_name"),
                    ("corporate_inquiries", "company_name")]:
    res = db[coll].delete_many({field: TEST_RE})
    res2 = db[coll].delete_many({"email": {"$regex": "^TEST", "$options": "i"}})
    print(coll, "deleted", res.deleted_count + res2.deleted_count)

print("files deleted:", db.files.delete_many({"original_filename": TEST_RE}).deleted_count)
print("test users deleted:", db.users.delete_many({"email": {"$regex": "^test_", "$options": "i"}}).deleted_count)
print("files remaining:", db.files.count_documents({}))
print("applications remaining:", db.applications.count_documents({}))
