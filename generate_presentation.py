#!/usr/bin/env python3
"""
Generate PowerPoint presentation from markdown file
Uses python-pptx library to create slides
"""

import re
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor

def parse_markdown_slides(md_content):
    """Parse markdown content into individual slides"""
    # Split by slide markers
    slides = []
    current_slide = []
    
    lines = md_content.split('\n')
    i = 0
    
    while i < len(lines):
        line = lines[i]
        
        # Check for slide separator
        if line.strip() == '---':
            if current_slide:
                slides.append('\n'.join(current_slide))
                current_slide = []
        else:
            current_slide.append(line)
        
        i += 1
    
    # Add last slide
    if current_slide:
        slides.append('\n'.join(current_slide))
    
    return slides

def extract_slide_title(slide_content):
    """Extract title from slide content"""
    lines = slide_content.strip().split('\n')
    for line in lines:
        if line.startswith('## Slide '):
            # Extract title after "Slide N: "
            match = re.search(r'## Slide \d+: (.+)', line)
            if match:
                # Remove emojis for cleaner titles
                title = match.group(1)
                title = re.sub(r'[\U0001F300-\U0001F9FF]', '', title).strip()
                return title
    return "Untitled Slide"

def is_code_block(text):
    """Check if text contains code block"""
    return '```' in text

def extract_code_blocks(text):
    """Extract code blocks from text"""
    code_blocks = []
    parts = text.split('```')
    
    for i in range(1, len(parts), 2):
        if i < len(parts):
            code = parts[i]
            # Remove language identifier (first line)
            lines = code.split('\n')
            if lines and lines[0].strip() in ['python', 'json', 'markdown', 'csv', '']:
                code = '\n'.join(lines[1:])
            else:
                code = '\n'.join(lines)
            code_blocks.append(code.strip())
    
    return code_blocks

def clean_text(text):
    """Remove markdown formatting and emojis"""
    # Remove code blocks
    text = re.sub(r'```[\s\S]*?```', '', text)
    # Remove emojis
    text = re.sub(r'[\U0001F300-\U0001F9FF]', '', text)
    # Remove inline code
    text = re.sub(r'`([^`]+)`', r'\1', text)
    # Remove bold
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    # Remove links but keep text
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    # Remove markdown headers
    text = re.sub(r'^#+\s+', '', text, flags=re.MULTILINE)
    return text.strip()

def add_title_slide(prs, title, subtitle):
    """Add title slide"""
    slide_layout = prs.slide_layouts[0]  # Title slide layout
    slide = prs.slides.add_slide(slide_layout)
    
    title_shape = slide.shapes.title
    subtitle_shape = slide.placeholders[1]
    
    title_shape.text = title
    subtitle_shape.text = subtitle
    
    # Format title
    title_frame = title_shape.text_frame
    title_frame.paragraphs[0].font.size = Pt(44)
    title_frame.paragraphs[0].font.bold = True
    title_frame.paragraphs[0].font.color.rgb = RGBColor(0, 102, 204)

def add_content_slide(prs, title, content, slide_num):
    """Add content slide with title and bullet points"""
    slide_layout = prs.slide_layouts[1]  # Title and content layout
    slide = prs.slides.add_slide(slide_layout)
    
    # Set title
    title_shape = slide.shapes.title
    title_shape.text = f"{title}"
    title_shape.text_frame.paragraphs[0].font.size = Pt(32)
    title_shape.text_frame.paragraphs[0].font.bold = True
    
    # Process content
    content_box = slide.placeholders[1]
    text_frame = content_box.text_frame
    text_frame.clear()
    text_frame.word_wrap = True
    
    # Parse content
    lines = content.split('\n')
    current_paragraph = None
    
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        
        # Check for bullet points
        if line.startswith('- ') or line.startswith('* ') or line.startswith('✅ ') or line.startswith('❌ ') or line.startswith('⚠️ '):
            # Remove bullet marker
            text = re.sub(r'^[-*✅❌⚠️]\s+', '', line)
            text = clean_text(text)
            
            if current_paragraph is None:
                p = text_frame.paragraphs[0]
            else:
                p = text_frame.add_paragraph()
            
            p.text = text
            p.level = 0
            p.font.size = Pt(14)
            current_paragraph = p
        
        elif line.startswith('  - ') or line.startswith('  * '):
            # Sub-bullet
            text = re.sub(r'^\s+[-*]\s+', '', line)
            text = clean_text(text)
            
            p = text_frame.add_paragraph()
            p.text = text
            p.level = 1
            p.font.size = Pt(12)
            current_paragraph = p
        
        else:
            # Regular text
            text = clean_text(line)
            if text:
                if current_paragraph is None:
                    p = text_frame.paragraphs[0]
                else:
                    p = text_frame.add_paragraph()
                
                p.text = text
                p.level = 0
                p.font.size = Pt(14)
                current_paragraph = p

def add_code_slide(prs, title, content):
    """Add slide with code"""
    slide_layout = prs.slide_layouts[5]  # Blank layout
    slide = prs.slides.add_slide(slide_layout)
    
    # Add title
    left = Inches(0.5)
    top = Inches(0.3)
    width = Inches(9)
    height = Inches(0.8)
    
    title_box = slide.shapes.add_textbox(left, top, width, height)
    title_frame = title_box.text_frame
    title_frame.text = title
    title_frame.paragraphs[0].font.size = Pt(28)
    title_frame.paragraphs[0].font.bold = True
    title_frame.paragraphs[0].font.color.rgb = RGBColor(0, 102, 204)
    
    # Extract code blocks
    code_blocks = extract_code_blocks(content)
    
    # Add text before code
    lines = content.split('```')[0].strip().split('\n')
    text_content = []
    for line in lines:
        line = line.strip()
        if line and not line.startswith('#'):
            text_content.append(clean_text(line))
    
    if text_content:
        left = Inches(0.5)
        top = Inches(1.2)
        width = Inches(9)
        height = Inches(1.0)
        
        text_box = slide.shapes.add_textbox(left, top, width, height)
        text_frame = text_box.text_frame
        text_frame.word_wrap = True
        
        for i, text in enumerate(text_content[:3]):  # Limit to 3 lines
            if i == 0:
                p = text_frame.paragraphs[0]
            else:
                p = text_frame.add_paragraph()
            p.text = text
            p.font.size = Pt(12)
    
    # Add code
    if code_blocks:
        left = Inches(0.5)
        top = Inches(2.5)
        width = Inches(9)
        height = Inches(4.5)
        
        code_box = slide.shapes.add_textbox(left, top, width, height)
        code_frame = code_box.text_frame
        code_frame.word_wrap = False
        
        code_text = code_blocks[0]
        # Limit code length
        code_lines = code_text.split('\n')[:20]  # Max 20 lines
        code_text = '\n'.join(code_lines)
        
        code_frame.text = code_text
        
        for paragraph in code_frame.paragraphs:
            paragraph.font.name = 'Courier New'
            paragraph.font.size = Pt(10)
            paragraph.font.color.rgb = RGBColor(0, 0, 0)
        
        # Add background
        fill = code_box.fill
        fill.solid()
        fill.fore_color.rgb = RGBColor(245, 245, 245)

def add_table_slide(prs, title, content):
    """Add slide with table"""
    slide_layout = prs.slide_layouts[5]  # Blank layout
    slide = prs.slides.add_slide(slide_layout)
    
    # Add title
    left = Inches(0.5)
    top = Inches(0.3)
    width = Inches(9)
    height = Inches(0.8)
    
    title_box = slide.shapes.add_textbox(left, top, width, height)
    title_frame = title_box.text_frame
    title_frame.text = title
    title_frame.paragraphs[0].font.size = Pt(28)
    title_frame.paragraphs[0].font.bold = True
    
    # Extract table from markdown
    lines = content.split('\n')
    table_lines = []
    in_table = False
    
    for line in lines:
        if '|' in line and not line.strip().startswith('#'):
            # Skip separator lines
            if re.match(r'^[\s\|:\-]+$', line):
                continue
            table_lines.append(line)
            in_table = True
        elif in_table and not line.strip():
            break
    
    if table_lines:
        # Parse table
        rows = []
        for line in table_lines:
            cells = [cell.strip() for cell in line.split('|')]
            # Remove empty first/last cells
            cells = [c for c in cells if c]
            if cells:
                rows.append(cells)
        
        if rows:
            # Create table
            num_rows = min(len(rows), 10)  # Limit rows
            num_cols = len(rows[0])
            
            left = Inches(0.5)
            top = Inches(1.5)
            width = Inches(9)
            height = Inches(4.5)
            
            table_shape = slide.shapes.add_table(num_rows, num_cols, left, top, width, height)
            table = table_shape.table
            
            # Fill table
            for i in range(min(num_rows, len(rows))):
                for j in range(min(num_cols, len(rows[i]))):
                    cell = table.rows[i].cells[j]
                    cell.text = clean_text(rows[i][j])
                    
                    # Format header row
                    if i == 0:
                        cell.fill.solid()
                        cell.fill.fore_color.rgb = RGBColor(0, 102, 204)
                        for paragraph in cell.text_frame.paragraphs:
                            paragraph.font.bold = True
                            paragraph.font.size = Pt(11)
                            paragraph.font.color.rgb = RGBColor(255, 255, 255)
                    else:
                        for paragraph in cell.text_frame.paragraphs:
                            paragraph.font.size = Pt(10)

def create_presentation(md_file_path, output_path):
    """Main function to create presentation"""
    print(f"Reading markdown from: {md_file_path}")
    
    with open(md_file_path, 'r', encoding='utf-8') as f:
        md_content = f.read()
    
    # Parse slides
    slides = parse_markdown_slides(md_content)
    print(f"Found {len(slides)} slides")
    
    # Create presentation
    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(7.5)
    
    # Process each slide
    for i, slide_content in enumerate(slides):
        if not slide_content.strip():
            continue
        
        print(f"Processing slide {i+1}...")
        
        # Extract title
        title = extract_slide_title(slide_content)
        
        # First slide is title slide
        if i == 0:
            subtitle = "Building High-Quality LLM Applications with Human Feedback\n\nData Science Team\nMarch 2026"
            add_title_slide(prs, title, subtitle)
        
        # Determine slide type and add
        elif '|' in slide_content and re.search(r'\|[^\|]+\|[^\|]+\|', slide_content):
            # Table slide
            add_table_slide(prs, title, slide_content)
        elif is_code_block(slide_content):
            # Code slide
            add_code_slide(prs, title, slide_content)
        else:
            # Regular content slide
            add_content_slide(prs, title, slide_content, i+1)
    
    # Save presentation
    prs.save(output_path)
    print(f"\n✅ Presentation saved to: {output_path}")
    print(f"   Total slides: {len(prs.slides)}")

if __name__ == "__main__":
    md_file = "MLFLOW_LABELING_PRESENTATION.md"
    output_file = "MLflow_Offline_Labeling_Presentation.pptx"
    
    create_presentation(md_file, output_file)
