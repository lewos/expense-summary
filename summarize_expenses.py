#!/usr/bin/env python3
"""
Monthly Expense Summary - Using AppleScript to read from Notes
Works with Notes in background - doesn't bring it to foreground
"""

import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from collections import OrderedDict
import time

def get_previous_month():
    """Get previous month name in Spanish"""
    months_es = {
        1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
        5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
        9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
    }
    last_month = datetime.now().replace(day=1) - timedelta(days=1)
    return months_es[last_month.month]

def ensure_notes_running():
    """Ensure Notes app is running in background without activating it"""
    applescript = '''
    tell application "System Events"
        set isRunning to (name of processes) contains "Notes"
    end tell
    
    if not isRunning then
        tell application "Notes"
            launch
        end tell
        delay 2
    end if
    '''
    
    try:
        subprocess.run(
            ['osascript', '-e', applescript],
            capture_output=True,
            text=True,
            timeout=10
        )
        time.sleep(1)  # Give it a moment to fully launch
    except Exception as e:
        print(f"⚠️  Error asegurando que Notes esté corriendo: {e}")

def get_note_via_applescript(note_title):
    """Get note content using AppleScript without activating Notes"""
    applescript = f'''
    tell application "Notes"
        set noteContent to ""
        set foundNote to false
        
        repeat with aNote in notes
            try
                if name of aNote contains "{note_title}" then
                    set noteContent to body of aNote
                    set foundNote to true
                    exit repeat
                end if
            end try
        end repeat
        
        return noteContent
    end tell
    '''
    
    try:
        result = subprocess.run(
            ['osascript', '-e', applescript],
            capture_output=True,
            text=True,
            timeout=15
        )
        
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
        
        # Debug: print any errors
        if result.stderr:
            print(f"⚠️  AppleScript stderr: {result.stderr}")
        
        return None
    except subprocess.TimeoutExpired:
        print("⏱️  Timeout al acceder a Notes")
        return None
    except Exception as e:
        print(f"❌ Error ejecutando AppleScript: {e}")
        return None

def parse_expenses(text):
    """Parse expense text and calculate totals - preserving order"""
    # Remove HTML tags if present (Notes might include them)
    text = re.sub(r'<[^>]+>', '\n', text)
    
    lines = text.strip().split('\n')
    categories = OrderedDict()
    current_category = None
    
    for line in lines:
        line = line.strip()
        
        # Skip empty lines and separator lines
        if not line or line == '=' or len(line) < 2:
            continue
        
        # Check if it's a category header (text only, no numbers at start)
        if re.match(r'^[A-Za-zÁÉÍÓÚáéíóúñÑ\/\s]+$', line) and not line.isspace():
            current_category = line
            if current_category not in categories:
                categories[current_category] = []
            continue
        
        # Extract amount from line (first number found)
        amount_match = re.match(r'^(\d+(?:\.\d+)?)', line)
        if amount_match and current_category:
            amount = float(amount_match.group(1))
            categories[current_category].append(amount)
    
    return categories

def generate_summary(categories, month):
    """Generate formatted summary"""
    output = []
    output.append("=" * 50)
    output.append(f"   RESUMEN DE GASTOS - {month} {datetime.now().year}")
    output.append("=" * 50)
    output.append("")
    
    grand_total = 0
    
    # Iterate in the order categories were added
    for category, amounts in categories.items():
        # Calculate total even if empty (will be 0)
        total = sum(amounts) * 1000  # Multiply by 1000
        grand_total += total
        count = len(amounts)
        
        # Show all categories, even empty ones
        output.append(f"{category:<30} ${total:>10.2f}  ({count} items)")
    
    output.append("")
    output.append("=" * 50)
    output.append(f"{'TOTAL GENERAL':<30} ${grand_total:>10.2f}")
    output.append("=" * 50)
    
    return "\n".join(output)

def main():
    if len(sys.argv) > 1:
        month = sys.argv[1].capitalize()
    else:
        month = get_previous_month()
    
    print(f"🔍 Buscando nota de gastos para: {month}")
    
    # Ensure Notes is running (but don't activate it)
    print("📝 Verificando que Notes esté corriendo...")
    ensure_notes_running()
    
    # Get note content via AppleScript
    note_content = get_note_via_applescript(month)
    
    if not note_content:
        print(f"❌ No se encontró una nota con título que contenga '{month}'")
        print("\n💡 Consejos:")
        print("  1. Verifica que la nota existe en Apple Notes")
        print(f"  2. Asegúrate que el título contiene '{month}'")
        print("  3. La nota debe estar sincronizada (no solo en iCloud)")
        return
    
    print(f"✓ Nota encontrada")
    
    # Parse expenses
    categories = parse_expenses(note_content)
    
    if not categories:
        print("⚠️  No se pudieron extraer categorías")
        print("\nPrimeros 300 caracteres del contenido:")
        print(note_content[:300])
        return
    
    print(f"✓ Se encontraron {len(categories)} categorías")
    
    # Generate summary
    summary = generate_summary(categories, month)
    
    # Print to console
    print("\n" + summary)
    
    # Save to file
    output_dir = Path.home() / "Documents" / "ExpenseSummaries"
    output_dir.mkdir(exist_ok=True)
    
    year = datetime.now().year
    output_file = output_dir / f"summary_{month}_{year}.txt"
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(summary)
    
    print(f"\n✓ Resumen guardado en: {output_file}")

if __name__ == "__main__":
    main()