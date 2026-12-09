# Voice AI Complaint Management System

A Python console application. Employees report IT problems by speaking in English, Hindi or a mix of both. Deepgram turns the speech into text, Gemini writes the complaint, the manager approves it, and IT resolves it.

## Start

1. Copy `.env.example`, name the copy `.env`, and add your Deepgram and Gemini keys.
2. Double-click `run.bat`.
3. On the first run, choose **Create demo accounts**. Every demo password is `Demo@1234`.

| Role | Demo login |
| --- | --- |
| Employee | asha@test.com |
| Manager | manager@test.com |
| Senior manager | head@test.com |
| IT agent | it1@test.com, it2@test.com |
| Administrator | admin@test.com |

Press Ctrl+C to leave any screen. Without keys, use **Type complaint** and fill in the details yourself.

## Try it

1. Log in as Asha, record or type a complaint, and submit it.
2. Log in as the manager and approve it.
3. Log in as an IT agent, take it and resolve it.
4. Log in as Asha again and confirm the fix.

## Run the tests

    run.bat test

## How the code is organized

| Part | Purpose |
| --- | --- |
| `main.py`, `app/menus.py` | Start the application and show the menu for each role |
| `app/screens/` | What people see, one file per module |
| `app/services/` | What each role can do, one file per module, with permission checks |
| `app/rules.py` | Business rules |
| `app/speech.py` | Microphone and Deepgram |
| `app/ai.py` | Gemini |
| `app/notifications.py` | Console and email notifications |
| `app/repositories.py`, `app/database.py` | SQL and the SQLite database |
| `tests/` | Tests, one file per module |

## Branches

Each branch builds on the one before it, so merge them into `main` in this order.

| Order | Branch | Adds |
| --- | --- | --- |
| 0 | `main` | Database, models and settings |
| 1 | `module-1-authentication` | Sign-up, login and roles |
| 2 | `module-2-voice-and-ai` | Recording, Deepgram and Gemini |
| 3 | `level-1-rules-and-notifications` | Business rules, reminders and notifications |
| 4 | `module-3-complaint-management` | Submitting and tracking complaints |
| 5 | `module-4-approval-management` | Manager approval |
| 6 | `module-5-it-queue` | IT queue and resolution |
| 7 | `module-6-admin-and-reports` | Administration and reports |

## Database

The database is kept in `%LOCALAPPDATA%\VoiceComplaint`, outside OneDrive, because syncing a database while it is in use can damage it. To start again from nothing, delete `complaints.db` there.
