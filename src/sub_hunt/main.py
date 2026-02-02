import typer
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich.progress import Progress, SpinnerColumn, TextColumn
from guessit import guessit
import os
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = typer.Typer()
console = Console()

API_KEY = os.getenv("OPENSUBTITLES_API_KEY")
BASE_URL = "https://api.opensubtitles.com/api/v1"

def search_subtitles(query: str, season: int = None, episode: int = None, languages: str = "en,pt-br"):
    """
    Search OpenSubtitles API for subtitles with optional season/episode filters.
    """
    headers = {
        "Api-Key": API_KEY,
        "Content-Type": "application/json",
        "User-Agent": "SubHunt v1.0"
    }
    
    params = {
        "query": query,
        "languages": languages,
        "order_by": "download_count",
        "order_direction": "desc"
    }
    
    # Add season/episode if detected
    if season:
        params["season_number"] = season
    if episode:
        params["episode_number"] = episode
    
    try:
        response = requests.get(f"{BASE_URL}/subtitles", headers=headers, params=params)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        console.print(f"[bold red]API Search Error:[/bold red] {e}")
        return None

def download_subtitle(file_id: int, save_path: str):
    """
    Get download link and save subtitle file.
    """
    headers = {
        "Api-Key": API_KEY,
        "Content-Type": "application/json",
        "User-Agent": "SubHunt v1.0"
    }
    
    payload = {"file_id": file_id}
    
    try:
        # 1. Request Download Link
        resp = requests.post(f"{BASE_URL}/download", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        
        link = data.get('link')
        if not link:
            console.print("[red]Error: API did not return a download link.[/red]")
            return False

        # 2. Download File
        with requests.get(link, stream=True) as r:
            r.raise_for_status()
            with open(save_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192): 
                    f.write(chunk)
                    
        return True

    except requests.exceptions.RequestException as e:
        console.print(f"[bold red]Download Error:[/bold red] {e}")
        return False

@app.command()
def main(path: str, lang: str = typer.Option("en,pt-br", help="Comma-separated languages (e.g. en,pt-br)")):
    """
    Search and download subtitles for the given video file.
    """
    if not API_KEY:
        console.print("[bold red]Error:[/bold red] OPENSUBTITLES_API_KEY not found in .env file.")
        raise typer.Exit(code=1)

    # Check file existence (warn if not found but proceed for testing)
    is_real_file = os.path.exists(path)
    if not is_real_file:
        console.print(f"[yellow]Warning:[/yellow] File '{path}' not found. Simulating search only.")

    console.print(f"[bold green]Analyzing file:[/bold green] {path}")
    
    # 1. Detect movie/episode info
    filename = os.path.basename(path)
    info = guessit(filename)
    
    title = info.get('title')
    season = info.get('season')
    episode = info.get('episode')
    year = info.get('year')

    # Show info table
    table = Table(title="Video Information")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="magenta")
    if title: table.add_row("Title", title)
    if year: table.add_row("Year", str(year))
    if season: table.add_row("Season", str(season))
    if episode: table.add_row("Episode", str(episode))
    console.print(table)
    console.print("")

    # 2. Search OpenSubtitles
    search_query = title or filename
    
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
        progress.add_task(description=f"Searching OpenSubtitles for '{search_query}'...", total=None)
        results = search_subtitles(search_query, season=season, episode=episode, languages=lang)
    
    if not results or not results.get('data'):
        console.print("[yellow]No subtitles found matching query + season/episode.[/yellow]")
        raise typer.Exit()

    # 3. Show Results
    sub_table = Table(title=f"Found {len(results['data'])} Subtitles")
    sub_table.add_column("#", style="dim")
    sub_table.add_column("Language", style="green")
    sub_table.add_column("Release Name", style="white")
    sub_table.add_column("Downloads", style="cyan")
    
    found_subs = []
    
    for idx, sub in enumerate(results['data'][:10], 1):
        attr = sub['attributes']
        # Handle multiple files in one sub (rare but happens), usually take first
        file_id = attr['files'][0]['file_id']
        
        found_subs.append({
            "id": sub['id'],
            "file_id": file_id,
            "name": attr['release'],
            "lang": attr['language']
        })
        
        sub_table.add_row(str(idx), attr['language'], attr['release'], str(attr['download_count']))
        
    console.print(sub_table)

    # 4. Prompt for Selection
    choice = Prompt.ask("\n[bold yellow]Select a number to download[/bold yellow] (or 'q' to quit)", default="1")
    
    if choice.lower() == 'q':
        console.print("Bye! 👋")
        raise typer.Exit()
        
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(found_subs):
            selected = found_subs[idx]
            
            # Determine save path
            if is_real_file:
                # Same name as video but .srt
                base_name = os.path.splitext(path)[0]
                save_path = f"{base_name}.{selected['lang']}.srt"
            else:
                # Fallback for testing
                save_path = f"{filename}.{selected['lang']}.srt"
            
            console.print(f"Downloading subtitle #{choice} to [underline]{save_path}[/underline]...")
            
            if download_subtitle(selected['file_id'], save_path):
                console.print(f"[bold green]Success! Subtitle saved to:[/bold green] {save_path}")
            else:
                console.print("[bold red]Failed to download subtitle.[/bold red]")
                
        else:
            console.print("[red]Invalid selection.[/red]")
    except ValueError:
        console.print("[red]Invalid input.[/red]")

if __name__ == "__main__":
    app()
