# Spotiflow

A self-hosted listening hub for Last.fm users. Spotiflow keeps recent listening actionable by syncing scrobbles into a local library, surfacing discovery and stats, helping curate playlists, and tracking concerts and queue health from one interface.

![Dashboard Preview](assets/dashboard_2025.png)

## 🚀 Features

-   **Unified Home Dashboard**: See sync status, queue health, setup warnings, and quick next actions in one place.
-   **Automatic Background Downloads**: Checks for new scrobbles every 30 minutes (configurable).
-   **Smart Deduplication**: Maintains a local database to prevent re-downloading existing songs.
-   **Plex-Ready Organization**: Automatically sorts files into `Artist/Album/Song.mp3`.
-   **Metadata Injection**: Embeds correct Artist, Title, and Album tags (ignoring messy YouTube titles).
-   **Modern Listening Hub UI**: Responsive shell with Home, Library, Explore, Playlists, Concerts, and Queue surfaces.
-   **Concert Explorations**: Find upcoming concerts for your favorite artists with advanced filtering (Top 50, Location, Global).
-   **Concert Reminders**: Set reminders for specific concerts and view them in a dedicated list.
-   **Playlist Analytics**: "Nerdy Attributes" (Hipster Index, Mood Analysis), reordering, and deep customization for playlists.
-   **Theming**: Fully customizable with a focus on a sleek Dark Mode experience.
-   **Unified Library Management**: Manage downloaded, pending, and failed items from one library surface.
-   **Explore**: Combine recommendations, mood stations, artist radar, and listening stats under one discovery section.
-   **Queue Management**: Monitor active and pending downloads in real-time with a dedicated queue page.
-   **Advanced Statistics**: Visualize your listening habits with top tracks, activity charts, listening streaks, and more.
-   **Setup Wizard**: Guided onboarding for credentials, download behavior, and first sync.
-   **Dockerized**: Easy deployment on local machines or NAS (Synology, Unraid, etc.).

## 📸 Screenshots

### Dashboard
Overview of your recent scrobbles and activity.
![Dashboard Preview](assets/dashboard_2025.png)

### Library
Browse your downloaded collection with album art and metadata.
![Library View](assets/library_2025.png)

### Statistics
Deep dive into your listening trends.
![Stats View](assets/stats_2025.png)

### Concerts
Find upcoming shows near you or globally.
![Concerts View](assets/concerts_2025.png)

### Playlist Insights
Analyze your playlists with unique metrics like "Hipster Index".
![Playlist Insights](assets/playlist_insights_2025.png)

### Undownloaded Tracks
See what's missing from your library and download everything with a single click.
![Undownloaded View](assets/undownloaded_2025.png)

### Job Queue
Track the status of your downloads in real-time.
![Jobs Page](assets/jobs_2025.png)

### Settings & Theming
Configure API keys, update intervals, and customize the look and feel of the app.
![Settings Page](assets/settings_2025.png)

## 🛠️ Tech Stack

-   **Frontend**: React, Vite, Tailwind CSS v4, Framer Motion, Lucide React
-   **Backend**: Python, FastAPI, APScheduler
-   **Core**: `yt-dlp` (for downloading), `ffmpeg` (for conversion), `mutagen` (for tagging)
-   **Database**: SQLite

## 📦 Installation

### Option 1: Local Development (Docker Compose)

1.  **Clone the repository**:
    ```bash
    git clone https://github.com/Stellanis/Spotiflow.git
    cd Spotiflow
    ```

2.  **Configure Environment**:
    Create a `.env` file in `backend/` (or set via Docker env vars):
    ```env
    LASTFM_API_KEY=your_api_key_here
    LASTFM_USER=your_username
    ```

3.  **Run**:
    ```bash
    docker-compose up --build -d
    ```

4.  **Access**:
    -   Frontend: `http://localhost:3001` (or `http://localhost:5173` for dev)
    -   Backend: `http://localhost:8000`

### Option 2: NAS Deployment (Portainer)

This project includes a `docker-compose.nas.yml` optimized for NAS setups.

1.  **Open Portainer** on your NAS.
2.  **Create a new Stack**.
3.  **Repository URL**: `https://github.com/Stellanis/Spotiflow.git`
4.  **Compose Path**: `docker-compose.nas.yml`
5.  **Environment Variables**:
    -   `LASTFM_API_KEY`: Your Last.fm API Key
    -   `LASTFM_USER`: Your Last.fm Username
6.  **Volume Mapping** (Crucial):
    Ensure the volume mapping in `docker-compose.nas.yml` uses variables or matches your NAS music folder path.
    
    **Environment Variables for Paths**:
    Add these to your Portainer Stack Environment variables:
    -   `HOST_MUSIC_PATH`: The absolute path to your music folder on the NAS (e.g., `/volume1/docker/data/Music`)
    -   `HOST_DATA_PATH`: The absolute path where you want to store app data (e.g., `/volume1/docker/appdata/spotiflow/data`)

7.  **Deploy Stack**.
    *Note: Portainer will build the image from the source code in the repository. This may take a few minutes.*

## 📂 Folder Structure

Downloaded music is organized automatically:

```
/downloads
├── Artist Name
│   └── Album Name
│       └── Song Title.mp3
└── Another Artist
    └── Album Name
        └── Song Title.mp3
```

## 🔧 Configuration

| Variable | Description | Default |
| :--- | :--- | :--- |
| `LASTFM_API_KEY` | **Required**. Get one at [last.fm/api](https://www.last.fm/api) | - |
| `LASTFM_USER` | **Required**. The user to fetch scrobbles for. | - |
| `LASTFM_API_SECRET` | Optional. Not currently used for public reads. | - |
| `SCROBBLE_UPDATE_INTERVAL` | Minutes between checks. | `30` |
| `SCROBBLE_LIMIT_COUNT` | Number of recent tracks to check. | `20` |
| `AUTO_DOWNLOAD` | `true` or `false`. | `true` |
| `HOST_MUSIC_PATH` | Docker/NAS host path mounted to `/app/downloads`. | - |
| `HOST_DATA_PATH` | Docker/NAS host path mounted to `/app/data`. | - |
| `SPOTIFLOW_AUTH_TOKEN` | Optional bearer token required for mutating API calls when set. | - |
| `SPOTIFLOW_CORS_ORIGINS` | Comma-separated allowed browser origins for direct backend calls. | `http://localhost:3001,http://localhost:5173` |

## 🤝 Contributing

Pull requests are welcome! For major changes, please open an issue first to discuss what you would like to change.

## 📄 License

[EUPL-1.2](https://eupl.eu/1.2/en/)
