@echo off
echo  Starting AI Agent Management System
echo 

:: Check if virtual environment exists
if not exist "venv\Scripts\activate.bat" (
    echo  Virtual environment not found!
    echo Please run setup_venv.bat first to create the virtual environment.
    pause
    exit /b 1
)

:: Activate virtual environment
echo  Activating virtual environment...
call venv\Scripts\activate.bat

:: Check if database setup is needed
echo  Checking database setup
python -c "from database import DatabaseManager; db = DatabaseManager(); print('✅ Database connection successful')" 2>nul
if errorlevel 1 (
    echo  Setting up database for first time...
    python setup_db.py
    if errorlevel 1 (
        echo  Database setup failed. Please check PostgreSQL installation.
        echo.
        echo Make sure PostgreSQL is running with these settings:
        echo   Host: localhost
        echo   Port: 5432  
        echo   User: postgres
        echo   Password: postgres
        echo.
        echo  Try running: install_postgres.bat
        pause
        exit /b 1
    )
)

:: Start the Streamlit application
echo.
echo  Starting Streamlit application...
echo  The app will open in your browser at: http://localhost:8501
echo.
echo   Press Ctrl+C to stop the application
echo.

streamlit run app.py

echo.
echo  Application stopped.
pause
