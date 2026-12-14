# TaskCraft - AI-Powered Task & Quiz Management System

A Flask web application with Admin, Teacher and Student modules. It uses Google Gemini AI to generate assignments and quiz questions automatically.

## Features

### Admin
- Secure admin login
- Add and manage staff (teachers)

### Staff (Teacher)
- Assign tasks and assignments to students
- Create quizzes with deadlines
- Upload task materials as PDF or image
- Use Gemini AI to generate assignments and quiz questions
- View student submissions and results

### Student
- View assigned tasks, quizzes and deadlines
- Read PDF and image materials shared by staff
- Get notifications for new tasks and approaching deadlines
- Submit assignments and attend quizzes before the deadline
- Auto-graded quiz results

## Tech Stack
Python, Flask, SQLite, HTML, CSS, Google Gemini AI

## How to Run
1. Clone the repo:
   git clone https://github.com/devadharshiniiii/Taskcraft.git
2. Install packages:
   pip install -r requirements.txt
3. Copy .env.example to .env and add your Gemini API key
4. Create the database:
   python create_db.py
5. Run the app:
   python app.py

## Screenshots
(add images here)

## Future Improvements
- Email notifications for deadlines
- Deployment on a cloud platform