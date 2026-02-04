import toga
from toga.style import Pack
from toga.style.pack import COLUMN, ROW, LEFT, RIGHT
import os
import threading
import asyncio
from guessit import guessit
from .hash_util import calculate_hash
from .main import search_subtitles, download_subtitle
from typing import Optional, List, Tuple, cast, Any

class SubHuntApp(toga.App):
    def startup(self):
        self.main_window: toga.MainWindow = toga.MainWindow(title="Sub-Hunt 🎬", size=(800, 600))

        # Info Area
        self.btn_pick = toga.Button("📂 Pick Video File", on_press=self.pick_file, style=Pack(margin=(0, 0, 10, 0)))
        self.lbl_file = toga.Label("No file selected", style=Pack(margin=(5, 0)))
        self.lbl_status = toga.Label("Ready", style=Pack(margin=(0, 0), font_style='italic'))
        
        info_box = toga.Box(
            children=[self.btn_pick, self.lbl_file, self.lbl_status],
            style=Pack(direction=COLUMN, margin=10)
        )

        # Results Table
        self.table = toga.Table(
            headings=["Lang", "Release Name", "Downloads"],
            style=Pack(flex=1, margin=10),
            multiple_select=False
        )

        # Download Button
        self.btn_download = toga.Button(
            "⬇️ Download Selected", 
            on_press=self.download_selected, 
            style=Pack(margin=10),
            enabled=False
        )

        # Main Layout
        main_box = toga.Box(
            children=[info_box, self.table, self.btn_download],
            style=Pack(direction=COLUMN, margin=10)
        )

        self.main_window.content = main_box
        self.main_window.show()

        # State
        self.current_file_path: Optional[str] = None
        self.search_results = []
        self._table_rows: List[Tuple[str, str, str]] = []
        self._row_key_to_index: dict[Tuple[str, str, str], int] = {}

        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            self._loop = asyncio.get_event_loop()

    def _window(self) -> toga.MainWindow:
        return cast(toga.MainWindow, self.main_window)

    def _normalize_release(self, value: str) -> str:
        for prefix in ("⭐ ", "✅ "):
            if value.startswith(prefix):
                return value[len(prefix):]
        return value

    async def pick_file(self, widget):
        try:
            file_path = await self._window().dialog(
                toga.OpenFileDialog("Select Video", file_types=["mkv", "mp4", "avi", "mov"])
            )
            if file_path:
                self.analyze_file(str(file_path))
        except ValueError:
            pass
        except AttributeError:
            try:
                file_path = await self._window().open_file_dialog("Select Video", file_types=["mkv", "mp4", "avi", "mov"])
                if file_path:
                    self.analyze_file(str(file_path))
            except:
                pass

    def analyze_file(self, path):
        self.current_file_path = path
        self.lbl_file.text = f"File: {os.path.basename(path)}"
        self.lbl_status.text = "Analyzing & Searching..."
        self.table.data = []
        self.btn_download.enabled = False
        
        threading.Thread(target=self._run_search, args=(path,), daemon=True).start()

    def _run_search(self, path):
        try:
            info = guessit(path)
            title = str(info.get('title', os.path.basename(path)))
            season = int(info['season']) if info.get('season') else None
            episode = int(info['episode']) if info.get('episode') else None
            year = int(info['year']) if info.get('year') else None
            
            file_hash = calculate_hash(path)
            results = search_subtitles(moviehash=file_hash, languages="pt-br")
            
            match_type = "HASH"
            if not results or not results.get('data'):
                match_type = "QUERY"
                results = search_subtitles(query=title, season=season, episode=episode, year=year, languages="pt-br")
            
            self._loop.call_soon_threadsafe(self._update_results, results, match_type, info)

        except Exception as e:
            self._loop.call_soon_threadsafe(self._set_status_error, str(e))

    def _set_status_error(self, message: str):
        self.lbl_status.text = f"Error: {message}"

    def _update_results(self, results, match_type, info):
        if not results or not results.get('data'):
            self.lbl_status.text = "No subtitles found (PT-BR)."
            return

        count = len(results['data'])
        self.lbl_status.text = f"Found {count} subtitles ({match_type} match)"
        
        self.search_results = results['data']
        table_data: List[Tuple[str, str, str]] = []
        self._row_key_to_index = {}
        
        release_group = str(info.get('release_group', '')).lower()
        
        for sub in results['data'][:30]:
            attr = sub['attributes']
            sub_release = attr['release']
            sub_release_lower = sub_release.lower()
            
            # Match Logic
            status_icon = ""
            if match_type == "HASH":
                status_icon = "⭐ "
            elif release_group and release_group in sub_release_lower:
                status_icon = "✅ "
            
            display_release = f"{status_icon}{sub_release}"
            row = (attr['language'], display_release, str(attr['download_count']))
            table_data.append(row)

            normalized_release = self._normalize_release(display_release)
            key = (attr['language'], normalized_release, str(attr['download_count']))
            self._row_key_to_index[key] = len(table_data) - 1

        self._table_rows = table_data
        self.table.data = table_data
        self.btn_download.enabled = True

    async def download_selected(self, widget):
        await self._download_selected(widget)

    async def _download_selected(self, widget):
        if not self.table.selection:
            await self._window().dialog(toga.InfoDialog("Warning", "Please select a subtitle."))
            return
        try:
            try:
                selected_row = self.table.selection
                idx = getattr(selected_row, "index", -1)
                if idx is None or idx < 0:
                    lang = getattr(selected_row, "lang", None)
                    release_name = getattr(selected_row, "release_name", None)
                    downloads = getattr(selected_row, "downloads", None)

                    if lang and release_name and downloads is not None:
                        normalized_release = self._normalize_release(str(release_name))
                        key = (str(lang), normalized_release, str(downloads))
                        idx = self._row_key_to_index.get(key, -1)
                    else:
                        row_data = getattr(selected_row, "data", selected_row)
                        if isinstance(row_data, list):
                            row_data = tuple(row_data)
                        if isinstance(row_data, tuple) and len(row_data) == 3:
                            normalized_release = self._normalize_release(str(row_data[1]))
                            key = (str(row_data[0]), normalized_release, str(row_data[2]))
                            idx = self._row_key_to_index.get(key, -1)
                        else:
                            idx = -1
            except Exception:
                idx = -1

            if idx == -1:
                self.lbl_status.text = "Selection not resolved."
                return

            sub_data = self.search_results[idx]
            file_id = sub_data['attributes']['files'][0]['file_id']
            lang = sub_data['attributes']['language']

            if not self.current_file_path:
                await self._window().dialog(toga.ErrorDialog("Error", "No file selected."))
                return
            base_name = os.path.splitext(self.current_file_path)[0]
            save_path = f"{base_name}.{lang}.srt"

            self.lbl_status.text = "Downloading..."

            ok = download_subtitle(file_id, save_path)
            if ok:
                self.lbl_status.text = "Download Success! ✅"
                await self._window().dialog(toga.InfoDialog("Success", f"Saved to:\n{os.path.basename(save_path)}"))
            else:
                self.lbl_status.text = "Download Failed ❌"
                await self._window().dialog(toga.ErrorDialog("Error", "Download failed."))
        except Exception as e:
            print(f"Selection Error: {e}")

def main():
    return SubHuntApp("Sub-Hunt", "com.gabrielhom.subhunt")

if __name__ == "__main__":
    main().main_loop()
