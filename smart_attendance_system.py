import streamlit as st
import cv2
import face_recognition
import os
import numpy as np
import pandas as pd
from datetime import datetime
import matplotlib.pyplot as plt
import pickle
from pathlib import Path

# =======================
# Configuration
# =======================
st.set_page_config(
    page_title="Smart Auto Attendance", 
    layout="wide",
    page_icon="🎓"
)

# Custom CSS for better UI
st.markdown("""
    <style>
    .main {
        padding: 0rem 1rem;
    }
    .stButton>button {
        width: 100%;
        background-color: #4CAF50;
        color: white;
        padding: 0.5rem;
        border-radius: 5px;
    }
    .success-box {
        padding: 1rem;
        border-radius: 5px;
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
        margin: 1rem 0;
    }
    </style>
""", unsafe_allow_html=True)

st.title("🎓 Smart Auto Face Registration & Attendance System")

# =======================
# Paths and Constants
# =======================
DATASET_PATH = "dataset"
ATTENDANCE_FILE = "attendance.csv"
ENCODINGS_FILE = "face_encodings.pkl"
ATTENDANCE_DATE_FILE = f"attendance_{datetime.now().strftime('%Y-%m-%d')}.csv"

# Create necessary directories
Path(DATASET_PATH).mkdir(exist_ok=True)

# =======================
# Initialize Session State
# =======================
if 'encodings_loaded' not in st.session_state:
    st.session_state.encodings_loaded = False
    st.session_state.encode_list_known = []
    st.session_state.class_names = []

if 'camera_active' not in st.session_state:
    st.session_state.camera_active = False

# =======================
# Load and Save Encodings with Caching
# =======================
@st.cache_data
def load_encodings_from_dataset():
    """Load face encodings from dataset and cache them"""
    images = []
    names = []
    
    if not os.path.exists(DATASET_PATH) or not os.listdir(DATASET_PATH):
        return [], []

    for person in os.listdir(DATASET_PATH):
        person_path = os.path.join(DATASET_PATH, person)
        if not os.path.isdir(person_path):
            continue
            
        for img_name in os.listdir(person_path):
            if not img_name.lower().endswith(('.jpg', '.jpeg', '.png')):
                continue
                
            img_path = os.path.join(person_path, img_name)
            img = cv2.imread(img_path)
            
            if img is None:
                continue

            # Convert to RGB properly
            if len(img.shape) == 2:
                img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
            elif img.shape[2] == 4:
                img = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
            else:
                img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

            img = img.astype(np.uint8)
            images.append(img)
            names.append(person)

    encode_list = []
    valid_names = []
    
    for img, name in zip(images, names):
        try:
            encodings = face_recognition.face_encodings(img)
            if len(encodings) > 0:
                encode_list.append(encodings[0])
                valid_names.append(name)
        except Exception as e:
            st.warning(f"Error encoding image for {name}: {str(e)}")
            continue

    return encode_list, valid_names

def save_encodings(encode_list, names):
    """Save encodings to pickle file for faster loading"""
    with open(ENCODINGS_FILE, 'wb') as f:
        pickle.dump({'encodings': encode_list, 'names': names}, f)

def load_encodings_from_file():
    """Load encodings from pickle file"""
    if os.path.exists(ENCODINGS_FILE):
        with open(ENCODINGS_FILE, 'rb') as f:
            data = pickle.load(f)
            return data['encodings'], data['names']
    return [], []

# =======================
# Attendance Functions
# =======================
def initialize_attendance_file():
    """Initialize attendance CSV file with headers if it doesn't exist"""
    if not os.path.exists(ATTENDANCE_FILE):
        df = pd.DataFrame(columns=['Name', 'Date', 'Time', 'Status'])
        df.to_csv(ATTENDANCE_FILE, index=False)
    
    # Also create daily attendance file
    if not os.path.exists(ATTENDANCE_DATE_FILE):
        df = pd.DataFrame(columns=['Name', 'Date', 'Time', 'Status'])
        df.to_csv(ATTENDANCE_DATE_FILE, index=False)

def mark_attendance(name):
    """Mark attendance for a student"""
    initialize_attendance_file()
    
    now = datetime.now()
    date_string = now.strftime("%Y-%m-%d")
    time_string = now.strftime("%H:%M:%S")
    
    # Check if already marked today
    try:
        df = pd.read_csv(ATTENDANCE_FILE)
        today_records = df[(df['Name'] == name) & (df['Date'] == date_string)]
        
        if len(today_records) > 0:
            return False  # Already marked
    except:
        df = pd.DataFrame(columns=['Name', 'Date', 'Time', 'Status'])
    
    # Mark attendance
    new_record = pd.DataFrame({
        'Name': [name],
        'Date': [date_string],
        'Time': [time_string],
        'Status': ['Present']
    })
    
    df = pd.concat([df, new_record], ignore_index=True)
    df.to_csv(ATTENDANCE_FILE, index=False)
    
    # Also save to daily file
    try:
        df_daily = pd.read_csv(ATTENDANCE_DATE_FILE)
    except:
        df_daily = pd.DataFrame(columns=['Name', 'Date', 'Time', 'Status'])
    
    df_daily = pd.concat([df_daily, new_record], ignore_index=True)
    df_daily.to_csv(ATTENDANCE_DATE_FILE, index=False)
    
    return True

# =======================
# Register New Student
# =======================
def register_new_student(frame, name):
    """Register a new student with face image"""
    # Check if face is detected
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    face_locations = face_recognition.face_locations(rgb_frame)
    
    if len(face_locations) == 0:
        return False, "No face detected in the image"
    
    if len(face_locations) > 1:
        return False, "Multiple faces detected. Please ensure only one person is in frame"
    
    # Create person directory
    person_path = os.path.join(DATASET_PATH, name)
    Path(person_path).mkdir(exist_ok=True)
    
    # Count existing images
    img_count = len([f for f in os.listdir(person_path) if f.endswith(('.jpg', '.jpeg', '.png'))])
    
    # Save image
    img_path = os.path.join(person_path, f"{img_count + 1}.jpg")
    cv2.imwrite(img_path, frame)
    
    # Reload encodings
    st.cache_data.clear()
    
    return True, f"Successfully registered {name}"

# =======================
# Sidebar: Registration
# =======================
st.sidebar.header("👤 Student Registration")
st.sidebar.markdown("---")

new_name = st.sidebar.text_input("Enter Student Name", key="student_name")

col1, col2 = st.sidebar.columns(2)

with col1:
    if st.button("📸 Capture", key="capture_btn"):
        if new_name.strip() == "":
            st.sidebar.error("Please enter a name first!")
        else:
            cap = cv2.VideoCapture(0)
            ret, frame = cap.read()
            cap.release()
            
            if ret:
                success, message = register_new_student(frame, new_name.strip())
                if success:
                    st.sidebar.success(message)
                    st.balloons()
                else:
                    st.sidebar.error(message)
            else:
                st.sidebar.error("Failed to capture image from camera")

with col2:
    if st.button("🔄 Reload", key="reload_btn"):
        st.cache_data.clear()
        st.session_state.encodings_loaded = False
        st.sidebar.success("Encodings reloaded!")
        st.rerun()

# File upload option
st.sidebar.markdown("---")
st.sidebar.subheader("Or Upload Photo")
uploaded_file = st.sidebar.file_uploader("Choose an image", type=['jpg', 'jpeg', 'png'])

if uploaded_file is not None and new_name.strip() != "":
    if st.sidebar.button("Upload & Register"):
        # Read uploaded file
        file_bytes = np.asarray(bytearray(uploaded_file.read()), dtype=np.uint8)
        frame = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        
        success, message = register_new_student(frame, new_name.strip())
        if success:
            st.sidebar.success(message)
            st.balloons()
        else:
            st.sidebar.error(message)

# =======================
# Load Encodings
# =======================
if not st.session_state.encodings_loaded:
    with st.spinner("Loading face encodings..."):
        encode_list, names = load_encodings_from_dataset()
        st.session_state.encode_list_known = encode_list
        st.session_state.class_names = names
        st.session_state.encodings_loaded = True
        
        if len(encode_list) > 0:
            st.success(f"✅ Loaded {len(encode_list)} face encodings for {len(set(names))} students")
        else:
            st.info("ℹ️ No registered students found. Please register students first.")

# =======================
# Main Content: Two Columns
# =======================
col_camera, col_dashboard = st.columns([1, 1])

# =======================
# Left Column: Attendance Camera
# =======================
with col_camera:
    st.subheader("📹 Live Attendance")
    
    FRAME_WINDOW = st.empty()
    status_placeholder = st.empty()
    
    camera_col1, camera_col2 = st.columns(2)
    
    with camera_col1:
        start_camera = st.button("▶️ Start Camera", key="start_camera")
    
    with camera_col2:
        stop_camera = st.button("⏹️ Stop Camera", key="stop_camera")
    
    if start_camera:
        st.session_state.camera_active = True
    
    if stop_camera:
        st.session_state.camera_active = False
        FRAME_WINDOW.empty()
        status_placeholder.empty()
    
    if st.session_state.camera_active and len(st.session_state.encode_list_known) > 0:
        cap = cv2.VideoCapture(0)
        
        # Set camera properties for better performance
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        frame_count = 0
        process_every_n_frames = 3  # Process every 3rd frame for better performance
        
        while st.session_state.camera_active:
            ret, frame = cap.read()
            
            if not ret:
                status_placeholder.error("❌ Failed to capture camera frame")
                break
            
            frame_count += 1
            
            # Process face recognition every N frames
            if frame_count % process_every_n_frames == 0:
                # Resize for faster processing
                small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
                rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
                
                # Detect faces
                faces = face_recognition.face_locations(rgb_small)
                encodes = face_recognition.face_encodings(rgb_small, faces)
                
                for encodeFace, faceLoc in zip(encodes, faces):
                    # Compare faces
                    matches = face_recognition.compare_faces(
                        st.session_state.encode_list_known, 
                        encodeFace,
                        tolerance=0.5
                    )
                    faceDis = face_recognition.face_distance(
                        st.session_state.encode_list_known, 
                        encodeFace
                    )
                    
                    # Scale back coordinates
                    y1, x2, y2, x1 = faceLoc
                    y1, x2, y2, x1 = y1*4, x2*4, y2*4, x1*4
                    
                    if True in matches:
                        matchIndex = np.argmin(faceDis)
                        
                        if matches[matchIndex]:
                            name = st.session_state.class_names[matchIndex].upper()
                            confidence = round((1 - faceDis[matchIndex]) * 100, 2)
                            
                            # Draw green rectangle for recognized face
                            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                            cv2.rectangle(frame, (x1, y2 - 35), (x2, y2), (0, 255, 0), cv2.FILLED)
                            cv2.putText(frame, f"{name} ({confidence}%)", 
                                      (x1 + 6, y2 - 6),
                                      cv2.FONT_HERSHEY_DUPLEX, 0.6, (255, 255, 255), 1)
                            
                            # Mark attendance
                            if mark_attendance(name):
                                status_placeholder.success(f"✅ Attendance marked for {name}")
                    else:
                        # Draw red rectangle for unknown face
                        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
                        cv2.rectangle(frame, (x1, y2 - 35), (x2, y2), (0, 0, 255), cv2.FILLED)
                        cv2.putText(frame, "UNKNOWN", (x1 + 6, y2 - 6),
                                  cv2.FONT_HERSHEY_DUPLEX, 0.6, (255, 255, 255), 1)
            
            # Display frame
            FRAME_WINDOW.image(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        
        cap.release()
        cv2.destroyAllWindows()

# =======================
# Right Column: Dashboard
# =======================
with col_dashboard:
    st.subheader("📊 Attendance Dashboard")
    
    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["📋 Today's Attendance", "📈 Statistics", "📅 All Records"])
    
    with tab1:
        if os.path.exists(ATTENDANCE_DATE_FILE):
            df_today = pd.read_csv(ATTENDANCE_DATE_FILE)
            
            if not df_today.empty:
                st.metric("Total Present Today", len(df_today))
                st.dataframe(df_today, use_container_width=True)
            else:
                st.info("No attendance records for today yet.")
        else:
            st.info("No attendance records for today yet.")
    
    with tab2:
        if os.path.exists(ATTENDANCE_FILE):
            df = pd.read_csv(ATTENDANCE_FILE)
            
            if not df.empty:
                # Attendance count per student
                st.markdown("#### Attendance Count by Student")
                count = df['Name'].value_counts()
                
                # Bar chart
                fig, ax = plt.subplots(figsize=(10, 6))
                count.plot(kind='bar', ax=ax, color='#4CAF50')
                ax.set_title('Attendance Summary', fontsize=14, fontweight='bold')
                ax.set_xlabel('Students', fontsize=12)
                ax.set_ylabel('Days Present', fontsize=12)
                ax.grid(axis='y', alpha=0.3)
                plt.xticks(rotation=45, ha='right')
                plt.tight_layout()
                st.pyplot(fig)
                
                # Attendance over time (line chart)
                st.markdown("#### Attendance Trend Over Time")
                df['Date'] = pd.to_datetime(df['Date'])
                daily_count = df.groupby('Date').size().reset_index(name='Count')
                
                fig2, ax2 = plt.subplots(figsize=(10, 6))
                ax2.plot(daily_count['Date'], daily_count['Count'], 
                        marker='o', linewidth=2, markersize=8, color='#2196F3')
                ax2.set_title('Daily Attendance Trend', fontsize=14, fontweight='bold')
                ax2.set_xlabel('Date', fontsize=12)
                ax2.set_ylabel('Number of Students', fontsize=12)
                ax2.grid(True, alpha=0.3)
                plt.xticks(rotation=45, ha='right')
                plt.tight_layout()
                st.pyplot(fig2)
                
                # Summary metrics
                col_m1, col_m2, col_m3 = st.columns(3)
                with col_m1:
                    st.metric("Total Students", len(df['Name'].unique()))
                with col_m2:
                    st.metric("Total Records", len(df))
                with col_m3:
                    st.metric("Days Tracked", len(df['Date'].unique()))
            else:
                st.info("No attendance data available yet.")
        else:
            st.info("No attendance data available yet.")
    
    with tab3:
        if os.path.exists(ATTENDANCE_FILE):
            df_all = pd.read_csv(ATTENDANCE_FILE)
            
            if not df_all.empty:
                # Filter options
                filter_col1, filter_col2 = st.columns(2)
                
                with filter_col1:
                    selected_student = st.selectbox(
                        "Filter by Student",
                        ['All'] + sorted(df_all['Name'].unique().tolist())
                    )
                
                with filter_col2:
                    selected_date = st.date_input(
                        "Filter by Date",
                        value=None
                    )
                
                # Apply filters
                filtered_df = df_all.copy()
                
                if selected_student != 'All':
                    filtered_df = filtered_df[filtered_df['Name'] == selected_student]
                
                if selected_date:
                    filtered_df = filtered_df[filtered_df['Date'] == str(selected_date)]
                
                st.dataframe(filtered_df, use_container_width=True)
                
                # Download button
                csv = filtered_df.to_csv(index=False)
                st.download_button(
                    label="📥 Download as CSV",
                    data=csv,
                    file_name=f"attendance_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv"
                )
            else:
                st.info("No attendance records available yet.")
        else:
            st.info("No attendance records available yet.")

# =======================
# Footer
# =======================
st.markdown("---")
st.markdown("""
    <div style='text-align: center; color: #666; padding: 1rem;'>
        <p>🎓 Smart Auto Attendance System | Built with Streamlit & Face Recognition</p>
    </div>
""", unsafe_allow_html=True)
