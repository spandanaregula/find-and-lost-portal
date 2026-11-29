FINDIT - LOST & FOUND PORTAL
============================

TECHNOLOGIES
- Python
- Flask
- SQLite
- HTML
- CSS
- JavaScript

PROJECT FEATURES
1. User registration and login
2. Password hashing
3. Report Lost or Found items
4. View Lost and Found items on homepage
5. User dashboard with report counts
6. Edit and delete own reports
7. Submit a claim for a Found item
8. View personal claim status
9. Admin login and dashboard
10. Admin can view/delete users and reports
11. Admin can approve or reject claim requests

FOLDER STRUCTURE
FindIt_Project/
    app.py
    requirements.txt
    README.txt
    findit.db          (created automatically when app runs)
    templates/
        base.html
        index.html
        login.html
        register.html
        report.html
        dashboard.html
        edit.html
        claim.html
        admin_login.html
        admin_dashboard.html
    static/
        style.css
        script.js

HOW TO RUN ON WINDOWS
1. Extract FindIt_Project.zip.
2. Open the extracted FindIt_Project folder in VS Code.
3. Open Terminal > New Terminal.
4. (Optional but recommended) Create a virtual environment:
       python -m venv .venv
5. Activate it:
       .venv\Scripts\activate
6. Install Flask:
       pip install -r requirements.txt
7. Run:
       python app.py
8. Open this address in your browser:
       http://127.0.0.1:5000

USER ACCOUNT
- Open Register and create your own user account.
- Then login with the same email and password.
- Admin credentials are separate from normal user login.

ADMIN LOGIN
- URL: http://127.0.0.1:5000/admin-login
- Username: admin
- Password: admin123

DATABASE NOTE
- SQLite database file findit.db is created automatically in the project folder.
- If you want a completely fresh database, stop the server and delete findit.db.
  It will be recreated the next time you run app.py.
- Deleting the database removes all saved accounts, reports and claims.

IMPORTANT
- This is a student demonstration project. Before deploying publicly,
  change the Flask secret key and admin credentials, add CSRF protection,
  and use a production server instead of Flask debug mode.
