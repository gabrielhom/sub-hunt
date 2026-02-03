import typer
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt
from rich.progress import Progress, SpinnerColumn, TextColumn
from guessit import guessit # type: ignore
import os
import requests
from dotenv import load_dotenv
from typing import Optional, Any
from .hash_util import calculate_hash

# Load environment variables
load_dotenv()

app = typer.Typer()
console = Console()

API_KEY = os.getenv("OPENSUBTITLES_API_KEY")
BASE_URL = "https://api.opensubtitles.com/api/v1"

def search_subtitles(
    query: Optional[str] = None, 
    moviehash: Optional[str] = None, 
    season: Optional[int] = None, 
    episode: Optional[int] = None, 
    year: Optional[int] = None,
    languages: str = "en,pt-br"
) -> Optional[dict[str, Any]]:
    """
    Search OpenSubtitles API by Hash (preferred) or Query.
    """
    if not API_KEY:
        return None

    headers = {
        "Api-Key": API_KEY,
        "Content-Type": "application/json",
        "User-Agent": "SubHunt v1.0"
    }
    
    params: dict[str, Any] = {
        "languages": languages,
        "order_by": "download_count",
        "order_direction": "desc"
    }

    if moviehash:
        params["moviehash"] = moviehash
    elif query:
        params["query"] = query
        if season: params["season_number"] = season
        if episode: params["episode_number"] = episode
        if year: params["year"] = year
    
    try:
        response = requests.get(f"{BASE_URL}/subtitles", headers=headers, params=params)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        console.print(f"[bold red]API Search Error:[/bold red] {e}")
        return None

def download_subtitle(file_id: int, save_path: str) -> bool:
    """ Get download link and save subtitle file. """
    if not API_KEY:
        return False
        
    headers = {
        "Api-Key": API_KEY,
        "Content-Type": "application/json",
        "User-Agent": "SubHunt v1.0"
    }
    payload = {"file_id": file_id}
    try:
        resp = requests.post(f"{BASE_URL}/download", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        link = data.get('link')
        if not link: return False
        with requests.get(link, stream=True) as r:
            r.raise_for_status()
            with open(save_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192): f.write(chunk)
        return True
    except requests.exceptions.RequestException as e:
        console.print(f"[bold red]Download Error:[/bold red] {e}")
        return False

@app.command()
def main(path: str, lang: str = typer.Option("pt-br", help="Comma-separated languages")):
    """ Search and download subtitles for the given video file. """
    if not API_KEY:
        console.print("[bold red]Error:[/bold red] OPENSUBTITLES_API_KEY not found in .env file.")
        raise typer.Exit(code=1)

    is_real_file = os.path.exists(path)
    if not is_real_file:
        console.print(f"[yellow]Warning:[/yellow] File '{path}' not found. Simulating search only.")

    console.print(f"[bold green]Analyzing file:[/bold green] {path}")
    
    # 1. Metadata Detection
    filename = os.path.basename(path)
    info = guessit(filename)
    
    # Show info
    table = Table(title="Video Information")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="magenta")
    
    # Safely extract and cast values
    title = str(info.get('title', '')) if info.get('title') else None
    season = int(info['season']) if info.get('season') else None
    episode = int(info['episode']) if info.get('episode') else None
    year = int(info['year']) if info.get('year') else None
    release_group = str(info.get('release_group', '')) if info.get('release_group') else None
    
    if title: table.add_row("Title", title)
    if year: table.add_row("Year", str(year))
    if season: table.add_row("Season", str(season))
    if episode: table.add_row("Episode", str(episode))
    if release_group: table.add_row("Release Group", release_group)
    console.print(table)
    console.print("")

    results = None
    search_method = "query"

    # 2. Try Hash Search First
    if is_real_file:
        file_hash = calculate_hash(path)
        if file_hash:
            with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
                progress.add_task(description="Calculating hash & searching exact match...", total=None)
                results = search_subtitles(moviehash=file_hash, languages=lang)
            
            if results and results.get('total_count', 0) > 0:
                search_method = "hash"
                console.print("[bold green]✨ Perfect Match found by Hash![/bold green]")
            else:
                console.print("[yellow]No exact hash match found. Falling back to name search...[/yellow]")

    # 3. Fallback to Query Search
    if not results or results.get('total_count', 0) == 0:
        search_query = title or filename
        with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
            progress.add_task(description=f"Searching by name '{search_query}'...", total=None)
            results = search_subtitles(query=search_query, season=season, episode=episode, year=year, languages=lang)

    if not results or not results.get('data'):
        console.print("[yellow]No subtitles found.[/yellow]")
        raise typer.Exit()

    # 4. Show Results
    sub_table = Table(title=f"Found {len(results['data'])} Subtitles ({search_method.upper()} match)")
    sub_table.add_column("#", style="dim")
    sub_table.add_column("Language", style="green")
    sub_table.add_column("Release / Match", style="white")
    sub_table.add_column("Downloads", style="cyan")
    
    found_subs = []
    
    # Get detected release group
    detected_release = info.get('release_group', '')
    if detected_release:
        detected_release = str(detected_release).lower()
    
    best_matches = []

    for idx, sub in enumerate(results['data'][:10], 1):
        attr = sub['attributes']
        file_id = attr['files'][0]['file_id']
        sub_release_name = attr['release'].lower()
        
        # Determine match badge
        is_match = False
        if search_method == "hash":
            match_badge = "⭐ EXACT (Hash)"
            is_match = True
        elif detected_release and detected_release in sub_release_name:
            match_badge = f"✅ MATCH ({info.get('release_group')})"
            is_match = True
        else:
            match_badge = attr['release']
        
        sub_data = {
            "id": sub['id'],
            "file_id": file_id,
            "lang": attr['language'],
            "release": attr['release']
        }
        
        found_subs.append(sub_data)
        if is_match:
            best_matches.append(idx - 1) # Store index of match
            
        sub_table.add_row(str(idx), attr['language'], match_badge, str(attr['download_count']))
    
    console.print(sub_table)

    # 5. Download Selection
    default_choice = "1"
    
    # If we have matches, suggest the first one strongly
    if best_matches:
        best_idx = best_matches[0]
        console.print(f"\n[bold green]Recommended:[/bold green] #{best_idx + 1} matches your release group/hash.")
        default_choice = str(best_idx + 1)

    choice = Prompt.ask(
        f"\n[bold yellow]Select a number to download[/bold yellow] (default {default_choice})", 
        default=default_choice
    )
    
    if choice.lower() == 'q': raise typer.Exit()
        
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(found_subs):
            selected = found_subs[idx]
            base_name = os.path.splitext(path)[0]
            save_path = f"{base_name}.{selected['lang']}.srt" if is_real_file else f"downloaded.{selected['lang']}.srt"
            
            console.print(f"Downloading to [underline]{save_path}[/underline]...")
            if download_subtitle(selected['file_id'], save_path):
                console.print(f"[bold green]Success! 🎉[/bold green]")
            else:
                console.print("[bold red]Failed.[/bold red]")
    except ValueError:
        console.print("[red]Invalid input.[/red]")

if __name__ == "__main__":
    app()
