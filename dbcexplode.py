#!/usr/bin/env python3
"""
DBC File Converter - Extracts Databricks notebook (.dbc) to Python (.py)
"""

import zipfile
import os
import json
import base64
import sys
from pathlib import Path


def extract_dbc(dbc_file, output_dir=None):
    """
    Extract and convert a .dbc file to Python script(s)
    
    Args:
        dbc_file: Path to the .dbc file
        output_dir: Directory to save extracted files (default: same as dbc file)
    """
    dbc_path = Path(dbc_file)
    
    if not dbc_path.exists():
        print(f"Error: File '{dbc_file}' not found")
        return False
    
    if output_dir is None:
        output_dir = dbc_path.parent
    else:
        output_dir = Path(output_dir)
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        # .dbc files are ZIP archives
        with zipfile.ZipFile(dbc_path, 'r') as zip_ref:
            print(f"Extracting contents from '{dbc_path.name}'...")
            
            # List all files in the archive
            file_list = zip_ref.namelist()
            print(f"Found {len(file_list)} file(s) in archive")
            
            for file_name in file_list:
                print(f"\nProcessing: {file_name}")
                
                # Skip directory entries
                if file_name.endswith('/'):
                    print(f"  Skipping directory entry")
                    continue
                
                # Read the file content
                with zip_ref.open(file_name) as f:
                    content = f.read()
                
                # Try to parse as JSON (Databricks notebook format)
                try:
                    notebook_data = json.loads(content)
                    
                    # Extract Python code from notebook
                    if 'commands' in notebook_data:
                        # Extract base name for output file
                        base_name = Path(file_name).stem
                        if not base_name:
                            base_name = dbc_path.stem
                        
                        output_file = output_dir / f"{base_name}.py"
                        
                        print(f"Converting notebook to: {output_file}")
                        
                        with open(output_file, 'w', encoding='utf-8') as out_f:
                            # Write header
                            out_f.write(f"# Converted from Databricks notebook: {file_name}\n")
                            out_f.write(f"# Original file: {dbc_path.name}\n\n")
                            
                            # Extract and write commands
                            for idx, command in enumerate(notebook_data['commands'], 1):
                                cmd_content = command.get('command', '')
                                
                                # Write cell separator
                                out_f.write(f"\n# COMMAND ----------\n")
                                out_f.write(f"# Cell {idx}\n\n")
                                
                                # Write the command content
                                out_f.write(cmd_content)
                                out_f.write("\n")
                        
                        print(f"✓ Successfully created: {output_file}")
                    
                    else:
                        # Save raw JSON
                        output_file = output_dir / file_name
                        
                        # Create parent directory if needed
                        if output_file.parent != output_dir:
                            output_file.parent.mkdir(parents=True, exist_ok=True)
                        
                        with open(output_file, 'w', encoding='utf-8') as out_f:
                            json.dump(notebook_data, out_f, indent=2)
                        
                        print(f"✓ Saved JSON: {output_file}")
                
                except json.JSONDecodeError:
                    # Not a JSON file, save as-is
                    output_file = output_dir / file_name
                    
                    # Create parent directory if needed
                    if output_file.parent != output_dir:
                        output_file.parent.mkdir(parents=True, exist_ok=True)
                    
                    with open(output_file, 'wb') as out_f:
                        out_f.write(content)
                    
                    print(f"✓ Saved binary file: {output_file}")
            
            print(f"\n✓ Extraction complete! Files saved to: {output_dir}")
            return True
    
    except zipfile.BadZipFile:
        print(f"Error: '{dbc_file}' is not a valid ZIP/DBC file")
        return False
    except Exception as e:
        print(f"Error during extraction: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    if len(sys.argv) < 2:
        print("Usage: python dbcexplode.py <dbc_file> [output_dir]")
        print("\nExample:")
        print("  python dbcexplode.py match_freshfood.dbc")
        print("  python dbcexplode.py match_freshfood.dbc ./output")
        sys.exit(1)
    
    dbc_file = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else None
    
    success = extract_dbc(dbc_file, output_dir)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
