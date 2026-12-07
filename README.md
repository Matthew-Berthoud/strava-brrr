# Backyard Brrr Strava Activity Exporter

This repo helps you quickly import Strava activities into Backyard Brrr.
First you get set up with the Strava API to export your activities, and then you can upload them directly to Backyard Brrr!
Just follow the steps below...

## Setup

1. Install `uv` for managing `python`:
   ```zsh
   brew install uv
   ```
2. Clone the repo:
   ```zsh
   git clone git@github.com:Matthew-Berthoud/strava-brrr.git
   cd strava-brrr
   ```
3. Initialize the project dependencies:
   ```zsh
   uv sync
   ```

## Running the script

There are two ways to get your activities out of Strava:

- **Option A: Strava API.** Fast but Strava now requires a **paid Strava subscription** for API apps.
- **Option B: Strava data export.** Free, no API setup, but you request a new archive from Strava each time. Can take hours to show up in your email.

### Option A: Exporting with the Strava API

1. Set up an application in your Strava account:
   1. Go to [your Strava API settings](https://www.strava.com/settings/api) (logging in first if needed)
   2. Create a new application in your account (the application name, logo, and website all don't matter but need to be filled in)
      ![create strava application example](assets/strava-application.png)
2. Get your client secret and client id for this application, and put them in an `.env` file:
   ![get env info from strava](assets/client-info.png)

   ```zsh
   cp .env.example .env
    # now open .env and fill in fields
   ```

3. Run the script and follow the instructions it prints. You'll only have to do all the Strava setup the _first_ time you use the script. Subsequent uses take mere seconds!
   ```zsh
   uv run main.py
   ```
4. Check that `export.csv` has saved to the repo directory.

### Option B: Exporting with your Strava data archive (no subscription)

1. Request a download of your strava account:
   1. Go to the [Download your account](https://www.strava.com/athlete/download_my_account) page
   2. Click "Request download"
   3. NOTE: you can only do this once a week
2. Wait for Strava's email (could be a while), download the zip, and unzip it
3. Point the script at the `activities.csv` inside it:
   ```zsh
   uv run main.py --export path/to/activities.csv
   ```
4. Check that `export.csv` has saved to the repo directory.

## Uploading to Backyard Brrr

1. Go to the [results page](https://runsignup.com/Race/RegistrationLookup/?raceId=103877&renderMode=results_mode), and search for yourself. ![step 1](assets/1.png)
2. Click Log Activities. ![step 2](assets/2.png)
3. Click Import Activities from CSV. ![step 3](assets/3.png)
4. Upload your `export.csv`!

## Questions?

If you have any trouble, feel free to open an Issue or Slack message me!
