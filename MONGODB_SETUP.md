# MongoDB Setup Instructions

## Option 1: MongoDB Atlas (Free Cloud Database) ⭐ Recommended

### Step 1: Create MongoDB Account
1. Go to https://www.mongodb.com/cloud/atlas/register
2. Sign up with your email
3. Choose the **FREE M0 cluster**

### Step 2: Create a Cluster
1. Choose **AWS** as cloud provider
2. Select closest region (Mumbai for India)
3. Click "Create Cluster" (takes 3-5 minutes)

### Step 3: Create Database User
1. Go to **Database Access** (left sidebar)
2. Click "Add New Database User"
3. Username: `chatbot_user`
4. Password: Generate a strong password
5. User Privileges: **Read and write to any database**
6. Click "Add User"

### Step 4: Allow Network Access
1. Go to **Network Access** (left sidebar)
2. Click "Add IP Address"
3. Click "Allow Access from Anywhere" (or add `0.0.0.0/0`)
4. Click "Confirm"

### Step 5: Get Connection String
1. Go to **Database** (left sidebar)
2. Click "Connect" button on your cluster
3. Choose "Connect your application"
4. Copy the connection string (looks like):
   ```
   mongodb+srv://chatbot_user:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
   ```
5. Replace `<password>` with your actual password

### Step 6: Add to Your App

#### For Local Development:
Update `.env` file:
```
MONGODB_URI=mongodb+srv://chatbot_user:YOUR_PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
```

#### For Streamlit Cloud:
1. Go to your app settings
2. Click "Secrets"
3. Add:
```toml
MONGODB_URI = "mongodb+srv://chatbot_user:YOUR_PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority"
```

---

## Option 2: Local MongoDB (For Testing Only)

### Install MongoDB Locally
```bash
# Windows
winget install MongoDB.Server

# Or download from: https://www.mongodb.com/try/download/community
```

### Connection String for Local:
```
MONGODB_URI=mongodb://localhost:27017/
```

---

## Database Structure

Your MongoDB will have these collections:

### 1. users
```json
{
  "user_id": "uuid",
  "class_grade": "12",
  "interests": "Software Development",
  "pin": "411001",
  "language": "English",
  "last_active": "2026-01-10T10:30:00"
}
```

### 2. conversations
```json
{
  "conversation_id": "uuid",
  "user_id": "uuid",
  "created_at": "2026-01-10T10:30:00",
  "last_updated": "2026-01-10T11:00:00"
}
```

### 3. messages
```json
{
  "message_id": "uuid",
  "conversation_id": "uuid",
  "role": "user",
  "content": "How to become a software developer?",
  "timestamp": "2026-01-10T10:30:15"
}
```

### 4. analytics
```json
{
  "query": "software developer",
  "category": "career",
  "count": 150,
  "last_asked": "2026-01-10T11:00:00"
}
```

---

## Benefits You Get

✅ **Persistent Chat History** - Resume conversations anytime
✅ **User Profiles** - Remember student details
✅ **Analytics** - Track popular career questions
✅ **Multi-device** - Access same chat on phone/laptop
✅ **Data Insights** - See which careers are most asked about

---

## Testing

Run your app locally:
```bash
streamlit run app.py
```

You should see: ✅ **Database Connected** in the sidebar

If not connected: ℹ️ **Database not connected (temporary session)** - app still works without MongoDB!
