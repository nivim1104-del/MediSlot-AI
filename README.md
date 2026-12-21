# MediSlot AI: Smart Hospital Appointment Management and Prediction System

MediSlot AI is a hospital appointment management web application with a machine-learning model that estimates how likely each booking is to be missed. Patients book, confirm and cancel appointments. Staff see the estimated risk, send reminders, read patients' replies and manage a waiting list. The prediction helps staff decide who needs an extra reminder. It never cancels an appointment on its own.

The project was built in stages: exploratory data analysis (EDA), model training, a MySQL database and a Streamlit application with a patient portal and an admin dashboard.

## Table of Contents

1. [Features](#features)
2. [Tools and Technologies](#tools-and-technologies)
3. [Dataset](#dataset)
4. [Exploratory Data Analysis](#exploratory-data-analysis)
5. [Machine Learning Model](#machine-learning-model)
6. [System Architecture](#system-architecture)
7. [Database Design](#database-design)
8. [Application Modules](#application-modules)
9. [Project Folder Structure](#project-folder-structure)
10. [Setup and Installation](#setup-and-installation)
11. [Results](#results)
12. [Limitations](#limitations)
13. [Future Work](#future-work)
14. [Author](#author)

## Features

- **Registration and login** for patients and administrators. Passwords are stored as salted scrypt hashes.
- **Appointment booking** by specialty, doctor, date and time. A database rule prevents two active bookings for the same doctor, date and time.
- **No-show risk prediction.** Every booking is scored by the trained model. The score, flag, risk category and model version are saved in the database.
- **Patient portal** with a sidebar, a personalised dashboard, the next appointment, notifications and a profile page.
- **Reminders and replies.** Staff send a reminder. The patient answers **Confirm - I will attend** or **Cancel - I cannot attend** and, when cancelling, writes the reason in their own words. The reply is saved with its date and time.
- **Admin dashboard** with live counts, charts, a searchable appointments table, an AI Predictions page, a Responses page, a Reminders page, a Waiting List page and patient and doctor lists.
- **Waiting list.** Patients join a specialty's waiting list. After a real cancellation, staff see matching patients and approve the booking.
- **15 medical departments** (such as Cardiology, Neurology and Pediatrics) with demo doctors, added to the original therapy specialties.

Design rules followed throughout:

- A prediction never cancels an appointment or releases a slot. Only an explicit patient cancellation or a staff action does.
- A patient who has not answered a reminder stays **Pending Response**. Silence is not treated as a no-show.
- Staff approve every waiting-list booking.
- Patients can only see their own records.

## Tools and Technologies

| Area | Tools |
|---|---|
| Language | Python (developed with Python 3.14 on Windows) |
| Analysis | Jupyter Notebook, Pandas, NumPy, Matplotlib, Seaborn |
| Machine learning | scikit-learn (Random Forest, Logistic Regression, calibration), Joblib |
| Application | Streamlit, Plotly |
| Database | MySQL 8, `mysql-connector-python`, `python-dotenv` |
| Editor | VS Code |

## Dataset

| Item | Details |
|---|---|
| Dataset name | Medical Appointments No-Show |
| Source | Mendeley Data |
| File format | CSV |
| Raw size | 49,593 rows x 26 columns |
| Cleaned size | 46,672 rows x 23 columns |
| Period covered | 20 June 2016 to 25 February 2022 |
| Record description | One row per therapy appointment, with patient, appointment, daily weather details and the attendance outcome |

Please check the dataset's licence on Mendeley Data before reusing or redistributing it.

**Data cleaning steps**

1. Removed 2,921 exact duplicate rows (49,593 to 46,672 rows).
2. Stripped whitespace and converted selected text labels to lowercase.
3. Converted `appointment_date`, `date_of_birth` and `entry_service_date` to datetime.
4. Set 812 negative `waiting_days` values to missing. No age above 120 was found; 84 ages over 100 were kept.
5. Created `appointment_day`, `weekday`, `month_num`, `hour`, `waiting_days` and `age_group`.
6. Dropped 10 columns, including `no_show_reason` (data leakage), `icd`, raw date and time fields, `date_of_birth`, age flags and helper columns.
7. Filled missing numeric values with the median and missing categories with `"Unknown"`.

Open data-quality items noted in the project: 885 identical rows remain after columns were dropped, and some `entry_service_date` errors produce very large `waiting_days` values.

## Exploratory Data Analysis

The analysis used `value_counts`, `groupby`, `crosstab`, `describe` and `isnull` in Pandas, and Matplotlib and Seaborn for count plots, histograms, box plots and heatmaps.

**Findings recorded in the EDA**

- **41,994** appointments were attended and **4,678** were no-shows, a no-show rate of **10.02%**.
- The no-show rate was highest on Sunday (13.7%) and lowest on Tuesday (8.9%) among the weekdays shown.
- The 17:00 hour had a 12.6% no-show rate and 18:00 had 7.1%.
- The afternoon shift had a 10.3% no-show rate compared with 9.7% in the morning.
- About 67% of appointments were in speech therapy, psychotherapy or physiotherapy. About 48% of rows were patients aged 12 or under (median age 11).
- Weather showed weak associations overall. Heavy cold had a 16.0% no-show rate compared with 8.7% for mild conditions.
- `rainy_day_before` and `storm_day_before` were perfectly correlated (1.0). `age` and `over_60` correlated at 0.84, and `under_12` and `patient_needs_companion` at 0.86.

These are associations in this dataset, not proof of cause and effect.

**Visualizations** 

The following image filenames are visible in the project folder screenshot:

### Category Analysis

<img width="1042" height="308" alt="Category Analysis" src="https://github.com/user-attachments/assets/388dcc39-8244-4a86-96a0-1896e9693e53" />


### Correlation Analysis

<img width="820" height="637" alt="Correlation Analysi" src="https://github.com/user-attachments/assets/0095587d-14c4-48fe-a88a-78000251fca2" />

### Trend Analysis

<img width="1032" height="276" alt="Trend Analysis" src="https://github.com/user-attachments/assets/0019ff97-00e3-448a-8aac-b20ada0cf2eb" />


### Distribution Analysis

<img width="1037" height="372" alt="Distribution Analysis¶" src="https://github.com/user-attachments/assets/2eac32bc-6a99-41c3-99f2-61d1ac4abe25" />

## Machine Learning Model

**Goal:** estimate the probability that a booked appointment will be a no-show, using only information known when the appointment is booked.

**Features used (13):** `specialty`, `gender`, `disability`, `city`, `appointment_shift`, `age`, `patient_needs_companion`, `appointment_day`, `appointment_weekday`, `appointment_month_num`, `appointment_hour`, `waiting_days`, `age_group`.

**Deliberately excluded**

| Column | Reason |
|---|---|
| `no_show_reason` | Data leakage: it is only known after the appointment |
| Weather columns and `heat_intensity` | The real weather is not known at booking time |
| `appointment_year` | The data ends in 2022, so new bookings fall outside the years the model saw |
| `appointment_date` | Replaced by weekday, month, day and hour features |

**Method**

1. Stratified split of 60% training, 20% validation and 20% test (the test set has 9,335 rows, of which 936 are no-shows).
2. A scikit-learn pipeline fills missing values, scales numeric columns and one-hot encodes categories, so the app applies exactly the same steps at prediction time.
3. Two class-weighted models were compared: Logistic Regression and Random Forest (300 trees).
4. The Random Forest was calibrated with sigmoid calibration (`CalibratedClassifierCV`), so its score can be read as an estimated probability.
5. The decision threshold (0.129) was chosen on validation data by the best F1 score.
6. The pipeline, threshold and feature list are saved with Joblib as `models/no_show_model.joblib` (model version `rf-calibrated-v1`).

**Risk categories** (interim values set in `backend/config.py`): Low below 0.08, Medium from 0.08 to 0.129, High at or above 0.129.

**Model file.** The trained model is about 126 MB, which is too large for GitHub, so it is not stored in this repository. Create it yourself with `python ml/train.py` (see setup below).

## System Architecture

```text
 Streamlit screens (frontend/)
   patient portal  |  admin dashboard
            |
            v
 Python modules (backend/)
   auth, booking, reminders, responses, waiting list, admin data
            |                               |
            v                               v
   MySQL database                  ml/predict.py + features.py
   (medislot_ai)                   loads models/no_show_model.joblib
```

When a patient books an appointment, `backend/features.py` builds the 13 model inputs from the patient's profile and the booking. The model returns a risk score, which is saved in the `predictions` table together with the model version.

## Database Design

MySQL database `medislot_ai` with 15 tables:

| Group | Tables |
|---|---|
| People | `users`, `patients` |
| Hospital | `specialties`, `doctors`, `doctor_schedules`, `locations` |
| Appointments | `appointments`, `predictions`, `notifications` |
| Replies and cancellations | `appointment_responses`, `cancellation_reasons`, `cancellations`, `reschedule_requests` |
| Waiting list | `waiting_list`, `slot_offers` |

Appointment statuses: `pending`, `confirmed`, `cancelled`, `attended`, `no_show`. The full schema is in [`database/schema.sql`](database/schema.sql), with later additions in `backend/migrate.py` and `backend/migrate_responses.py`.

## Application Modules

**Patient portal:** Home (personalised welcome, counts, next appointment with its doctor and attendance outlook, reminder cards), Book Appointment, My Appointments (confirm, cancel with a reason, request rescheduling), Notifications and Profile.

**Admin dashboard:** Dashboard (live counts and charts, including cancellation reasons and the latest patient responses), Appointments (search, filter and record outcomes), AI Predictions, Reminders, Responses, Waiting List, Patients and Doctors.

**Reminder flow:** staff send a reminder, the patient sees a card saying *"Your hospital appointment is approaching. Please confirm whether you will attend."*, and the reply appears on the admin dashboard and Responses page with the patient name, patient ID, appointment ID, department, doctor, date, reply, written reason and reply time. Reminders are simulated: they are saved in the database and shown in the app. No SMS or WhatsApp message is sent.

## Project Folder Structure

```text
MediSlot-AI/
├── backend/          database, login, booking, reminders, replies, waiting list, admin data
├── frontend/         Streamlit app, theme, patient and admin screens
├── ml/               train.py (train and save the model), predict.py
├── database/         schema.sql
├── dataset/          cleaned_dataset.csv
├── notebook/         EDA notebook
├── python/           data loading, cleaning, analysis and visualization notebooks
├── visualizations/   EDA charts
├── documentation/    project documents and screenshots
├── .env.example      example of the settings file you need to create
├── .gitignore
├── requirements.txt
└── README.md
```

## Setup and Installation

**You need:** Python, MySQL Server 8 with MySQL Workbench, and Git.

**1. Get the project and create a virtual environment**

```powershell
git clone https://github.com/nivim1104-del/MediSlot-AI
cd MediSlot-AI
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**2. Create your settings file.** Copy `.env.example` to a new file named `.env` and put your own MySQL password in it:

```text
DB_PASSWORD="your_mysql_password_here"
```

Never upload `.env` to GitHub.

**3. Create the database.** In MySQL Workbench, open `database/schema.sql` and run the whole script.

**4. Add the folders the code expects.** The code reads `Dataset/cleaned_dataset.csv` (capital D) and saves the model in `models/`. On Windows, folder names are not case-sensitive, so `dataset` works. On macOS or Linux, rename the folder to `Dataset`.

**5. Load starting data and the later database updates** (run one at a time):

```powershell
python backend/setup_data.py
python backend/migrate.py
python backend/migrate_responses.py
```

`setup_data.py` asks you to choose an admin email and password. It also creates the original specialties with demo doctors. `migrate.py` adds the 15 medical departments and the extra tables and columns, and it is safe to run again.

**6. Train the model.** This creates `models/no_show_model.joblib`:

```powershell
python ml/train.py
```

**7. Run the app**

```powershell
python -m streamlit run frontend/app.py
```

Open the address shown in the terminal (usually `http://localhost:8501`). Register a patient account on the Register tab, and log in with your admin email to see the admin dashboard.

## Results

Final test results of the calibrated Random Forest on 9,335 held-out appointments (no-show rate about 10%):

| Measure | Value |
|---|---|
| ROC-AUC | 0.714 |
| PR-AUC | 0.215 (random guessing would give about 0.10) |
| Recall for no-shows | 0.513 (480 of 936 caught) |
| Precision for no-shows | 0.218 |
| F1 for no-shows | 0.306 |
| Accuracy | 0.767 |
| Confusion matrix | [[6680, 1719], [456, 480]] |

Validation comparison before calibration:

| Model | ROC-AUC | PR-AUC |
|---|---|---|
| Logistic Regression | 0.607 | 0.147 |
| Random Forest | 0.730 | 0.227 |

**How to read this:** the model gives a moderate ability to identify appointments at risk of being missed. It is suitable for prioritising reminders and staff follow-up, not for cancelling or refusing appointments. Most scores fall close to the dataset's overall no-show rate of about 10%.

**Checked in the running application:** registration and login, booking with a saved risk score, confirm and cancel, the reminder card with confirm or cancel and a written reason, the Responses page, the cancellation-reasons chart, and the admin dashboard.

## Limitations

- The model was trained on historical **therapy** appointments. The 15 medical departments and new locations added to the app were not in its training data, so their scores are less reliable.
- The model is moderate (ROC-AUC 0.714). A risk score is an estimate, not a guarantee.
- Doctors and schedules are demo data.
- Reminders are simulated. No real messages are sent.
- Risk-category thresholds are interim values and have not been validated separately.
- This is a learning project. It does not meet the security, privacy or legal requirements of a real hospital system.

## Future Work

- A FastAPI backend between the application and the database
- Real SMS or WhatsApp reminders
- Slot offers that a waiting-list patient can accept or decline
- Rescheduling requests that staff can review and approve
- Admin pages for departments, locations, reports and CSV or Excel export
- Retraining the model on data that includes the new departments, with validated risk thresholds
- Model monitoring and regular retraining

## Author

- **Name:** Nivetha M
- **Student ID:** AF05313369
- **Organization:** Anudip Foundation
- **Course:** AIML
- **Batch Code:** ANP-D7444
