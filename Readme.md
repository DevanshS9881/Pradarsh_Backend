Prerequisites

   intsall Python 3.8+

   install Docker & Docker Compose 

   If u already have a local postgres setup , stop it by running the command
      sudo systemctl stop postgresql


Step 1: Set up the PostGIS Database

Create a docker-compose.yml file in your project root with the following content:

    version: '3'
    services:
      postgis_db:
        image: postgis/postgis:13-3.1
        environment:
          - POSTGRES_USER=myuser
          - POSTGRES_PASSWORD=mypassword
          - POSTGRES_DB=fra_atlas
        ports:
          - "5432:5432"
        volumes:
          - postgres_data:/var/lib/postgresql/data

    volumes:
      postgres_data:

    Start the database container:

    docker-compose up -d

    Your PostGIS database is now running.

Step 2: Set up the Python Environment

    Clone the repo

    inside the project directory Run
    
    1.python -m venv venv
    2.source venv/bin/activate
    3.pip install -r requirements.txt

    Create your .env file:
    Create a file named .env in the project root. This file will hold your database connection string. Copy the following content into it:

    # .env
    # For the Docker setup above:
    DATABASE_URL="postgresql://myuser:mypassword@localhost:5432/fra_atlas"
    SECRET_KEY="09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7"
    ALGORITHM="HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES=30

    # Initial Admin User for seeding the database
    FIRST_SUPERUSER_EMAIL="admin@gov.in"
    FIRST_SUPERUSER_PASSWORD="helloadmin"



Step 3: Run the Application

    Start the FastAPI server:

    uvicorn app.main:app --reload

    For adding dummy data
    open another terminal and run python seed.py
    Your API is now running at http://127.0.0.1:8000.

    For the documentation of apis run http://127.0.0.1:8000/docs
