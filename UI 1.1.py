import requests
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from io import BytesIO
from PIL import Image, ImageTk
import threading

UNSPLASH_ACCESS_KEY = '1mCHyRnH_wWPwkA6xRCwvF976gVcK3flxXVgBnH1y58'  # Replace with valid key from https://unsplash.com/developers

def get_wikipedia_attractions(destination, limit=20):
    """Fetch attractions from Wikipedia with improved error handling"""
    try:
        search_url = "https://en.wikipedia.org/w/api.php"
        query = f"Tourist attractions in {destination}"

        params = {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "utf8": 1
        }

        response = requests.get(search_url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        if "query" not in data or "search" not in data["query"]:
            print(f"No Wikipedia results found for {destination}")
            return []

        attractions = []
        seen_titles = set()

        for result in data["query"]["search"]:
            title = result["title"]
            if title in seen_titles:
                continue
            seen_titles.add(title)

            try:
                summary_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title.replace(' ', '_')}"
                summary_res = requests.get(summary_url, timeout=10)
                
                if summary_res.status_code == 200:
                    summary_data = summary_res.json()
                    description = summary_data.get("extract", "")
                    
                    # More lenient filtering
                    if description and len(description) > 50:
                        attractions.append({
                            "title": title,
                            "description": description
                        })

                if len(attractions) >= limit:
                    break
                    
            except Exception as e:
                print(f"Error fetching {title}: {e}")
                continue

        return attractions
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching Wikipedia data: {e}")
        return []
    except Exception as e:
        print(f"Unexpected error: {e}")
        return []

def get_unsplash_image(destination):
    """Fetch destination image from Unsplash"""
    try:
        url = "https://api.unsplash.com/search/photos"
        params = {
            "query": destination,
            "client_id": UNSPLASH_ACCESS_KEY,
            "per_page": 1
        }
        
        response = requests.get(url, params=params, timeout=10)
        
        if response.status_code == 401:
            print("Invalid Unsplash API key")
            return None
            
        response.raise_for_status()
        data = response.json()
        
        if data.get("results") and len(data["results"]) > 0:
            return data["results"][0]["urls"]["regular"]
        return None
        
    except Exception as e:
        print(f"Error fetching Unsplash image: {e}")
        return None

def create_itinerary(destination, num_days):
    """Create itinerary with better distribution"""
    attractions = get_wikipedia_attractions(destination, limit=num_days * 3)

    if not attractions:
        # Create placeholder itinerary if no attractions found
        itinerary = {}
        for day in range(1, num_days + 1):
            itinerary[f"Day {day}"] = [{
                "title": f"Explore {destination}",
                "description": f"Discover the local culture, cuisine, and hidden gems of {destination}. Visit local markets, try authentic restaurants, and interact with locals."
            }]
        return itinerary

    itinerary = {}
    per_day = max(1, len(attractions) // num_days)
    idx = 0

    for day in range(1, num_days + 1):
        day_items = attractions[idx:idx + per_day]
        
        if not day_items and idx < len(attractions):
            day_items = [attractions[idx]]
            idx += 1
        elif not day_items:
            day_items = [{
                "title": "Free Exploration Day",
                "description": f"Enjoy a free day exploring {destination} at your own pace. Visit local shops, cafes, or relax at your accommodation."
            }]
        
        itinerary[f"Day {day}"] = day_items
        idx += per_day

    return itinerary

def export_to_pdf(destination, itinerary, image_url):
    """Export itinerary to PDF with better formatting"""
    try:
        file_name = f"{destination.replace(' ', '_')}_itinerary.pdf"
        c = canvas.Canvas(file_name, pagesize=A4)
        width, height = A4
        margin = 50
        y = height - margin

        # Title
        c.setFont("Helvetica-Bold", 20)
        c.drawString(margin, y, f"{destination.title()} Travel Itinerary")
        y -= 30

        # Add image if available
        if image_url:
            try:
                img_response = requests.get(image_url, timeout=15)
                img_response.raise_for_status()
                img = ImageReader(BytesIO(img_response.content))
                img_width, img_height = img.getSize()
                aspect = img_height / float(img_width)
                img_display_width = width - 2 * margin
                img_display_height = img_display_width * aspect
                
                if img_display_height > 300:
                    img_display_height = 300
                    img_display_width = img_display_height / aspect
                    
                c.drawImage(img, margin, y - img_display_height, 
                          width=img_display_width, height=img_display_height)
                y -= (img_display_height + 20)
            except Exception as e:
                print(f"Could not load image: {e}")
                c.setFont("Helvetica-Oblique", 10)
                c.drawString(margin, y, "[Image could not be loaded]")
                y -= 30

        c.setFont("Helvetica", 12)

        # Add itinerary content
        for day, activities in itinerary.items():
            if y < 150:
                c.showPage()
                y = height - margin
                c.setFont("Helvetica", 12)

            c.setFont("Helvetica-Bold", 14)
            c.drawString(margin, y, day)
            y -= 20

            c.setFont("Helvetica", 12)
            for activity in activities:
                title = activity['title']
                desc = activity['description']
                
                # Draw title
                c.drawString(margin + 10, y, f"• {title}")
                y -= 15
                
                # Draw description
                lines = split_text(desc, width - 2 * margin - 20, c)
                for line in lines:
                    if y < 100:
                        c.showPage()
                        y = height - margin
                    c.drawString(margin + 20, y, line)
                    y -= 12
                y -= 10

        c.save()
        return file_name
        
    except Exception as e:
        raise Exception(f"Error creating PDF: {str(e)}")

def split_text(text, max_width, canvas_obj):
    """Split text into lines that fit within max_width"""
    words = text.split()
    lines = []
    current_line = ''
    
    for word in words:
        test_line = current_line + ' ' + word if current_line else word
        if canvas_obj.stringWidth(test_line, "Helvetica", 12) < max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word
            
    if current_line:
        lines.append(current_line)
        
    return lines

def generate_itinerary_gui():
    """Generate itinerary with threading to prevent UI freeze"""
    destination = entry_destination.get().strip()
    
    try:
        num_days = int(entry_days.get().strip())
    except ValueError:
        messagebox.showerror("Invalid Input", "Please enter a valid number of days.")
        return

    # Validate input
    if num_days > 10 or num_days < 1:
        messagebox.showerror("Input Error", "Please enter a number between 1 and 10 days.")
        return

    if not destination:
        messagebox.showerror("Input Error", "Please enter a destination.")
        return

    # Disable buttons during processing
    btn_generate.config(state="disabled")
    btn_pdf.config(state="disabled")
    progress_bar.start(10)
    
    output_text.delete(1.0, tk.END)
    output_text.insert(tk.END, f"🔍 Generating itinerary for {destination}...\n")
    output_text.insert(tk.END, "⏳ This may take a few moments...\n\n")

    def fetch_data():
        """Fetch data in background thread"""
        try:
            global current_itinerary, current_image_url, current_destination, photo_img
            
            # Fetch itinerary
            output_text.insert(tk.END, "📝 Fetching attractions from Wikipedia...\n")
            current_itinerary = create_itinerary(destination, num_days)
            
            # Fetch image
            output_text.insert(tk.END, "🖼️  Fetching destination image...\n\n")
            current_image_url = get_unsplash_image(destination)
            current_destination = destination

            if not current_itinerary:
                output_text.insert(tk.END, "❌ Could not find sufficient attractions.\n")
                return

            # Display itinerary
            output_text.delete(1.0, tk.END)
            output_text.insert(tk.END, f"✅ Itinerary for {destination} ({num_days} days)\n")
            output_text.insert(tk.END, "=" * 80 + "\n\n")
            
            for day, activities in current_itinerary.items():
                output_text.insert(tk.END, f"📅 {day}:\n")
                for act in activities:
                    desc_preview = act['description'][:200] + "..." if len(act['description']) > 200 else act['description']
                    output_text.insert(tk.END, f"\n• {act['title']}\n")
                    output_text.insert(tk.END, f"  {desc_preview}\n")
                output_text.insert(tk.END, "\n" + "-" * 80 + "\n\n")

            # Display image
            if current_image_url:
                try:
                    img_data = requests.get(current_image_url, timeout=15).content
                    img = Image.open(BytesIO(img_data))
                    img = img.resize((500, 300), Image.Resampling.LANCZOS)
                    photo_img = ImageTk.PhotoImage(img)
                    image_label.config(image=photo_img, text='')
                except Exception as e:
                    print(f"Error loading image: {e}")
                    image_label.config(image='', text="⚠️ Could not load image")
            else:
                image_label.config(image='', text="📷 No image available")

            output_text.insert(tk.END, "\n✅ Itinerary generated successfully!\n")
            output_text.insert(tk.END, "📄 Click 'Export to PDF' to save your itinerary.\n")

        except Exception as e:
            output_text.delete(1.0, tk.END)
            output_text.insert(tk.END, f"❌ Error: {str(e)}\n\n")
            output_text.insert(tk.END, "Please check your internet connection and try again.")
            
        finally:
            # Re-enable buttons
            btn_generate.config(state="normal")
            btn_pdf.config(state="normal")
            progress_bar.stop()

    # Run in separate thread to prevent UI freeze
    thread = threading.Thread(target=fetch_data, daemon=True)
    thread.start()

def save_pdf_gui():
    """Export itinerary to PDF"""
    if not current_itinerary:
        messagebox.showerror("No Itinerary", "Please generate the itinerary first.")
        return
    
    try:
        btn_pdf.config(state="disabled")
        progress_bar.start(10)
        
        filename = export_to_pdf(current_destination, current_itinerary, current_image_url)
        
        progress_bar.stop()
        btn_pdf.config(state="normal")
        
        messagebox.showinfo("✅ PDF Exported", f"PDF saved as:\n{filename}\n\nCheck your project folder!")
        
    except Exception as e:
        progress_bar.stop()
        btn_pdf.config(state="normal")
        messagebox.showerror("Error", f"Failed to create PDF:\n{str(e)}")

# ------------------- GUI SETUP -------------------

app = tk.Tk()
app.title("🌍 Smart Travel Itinerary Planner")
app.geometry("850x750")
app.resizable(True, True)

# Configure style
style = ttk.Style()
style.theme_use('clam')

# Header Frame
header_frame = tk.Frame(app, bg="#2196F3", height=60)
header_frame.grid(row=0, column=0, columnspan=2, sticky="ew")

header_label = tk.Label(
    header_frame, 
    text="✈️ Smart Travel Itinerary Planner", 
    font=("Arial", 18, "bold"),
    bg="#2196F3",
    fg="white"
)
header_label.pack(pady=15)

# Input Frame
input_frame = tk.Frame(app, padx=20, pady=20)
input_frame.grid(row=1, column=0, columnspan=2, sticky="ew")

tk.Label(input_frame, text="🌎 Destination:", font=("Arial", 11)).grid(row=0, column=0, padx=10, pady=10, sticky="e")
entry_destination = tk.Entry(input_frame, width=40, font=("Arial", 11))
entry_destination.grid(row=0, column=1, padx=10, pady=10)

tk.Label(input_frame, text="📅 Number of Days:", font=("Arial", 11)).grid(row=1, column=0, padx=10, pady=10, sticky="e")
entry_days = tk.Entry(input_frame, width=40, font=("Arial", 11))
entry_days.grid(row=1, column=1, padx=10, pady=10)

# Buttons Frame
button_frame = tk.Frame(app, pady=10)
button_frame.grid(row=2, column=0, columnspan=2)

btn_generate = tk.Button(
    button_frame, 
    text="🔍 Generate Itinerary", 
    command=generate_itinerary_gui, 
    bg="#4CAF50", 
    fg="white", 
    font=("Arial", 11, "bold"),
    width=20,
    height=2,
    cursor="hand2"
)
btn_generate.pack(side=tk.LEFT, padx=10)

btn_pdf = tk.Button(
    button_frame, 
    text="📄 Export to PDF", 
    command=save_pdf_gui, 
    bg="#FF9800", 
    fg="white", 
    font=("Arial", 11, "bold"),
    width=20,
    height=2,
    cursor="hand2"
)
btn_pdf.pack(side=tk.LEFT, padx=10)

# Progress Bar
progress_bar = ttk.Progressbar(app, mode='indeterminate')
progress_bar.grid(row=3, column=0, columnspan=2, sticky="ew", padx=20, pady=5)

# Output Text
output_frame = tk.Frame(app, padx=20, pady=10)
output_frame.grid(row=4, column=0, columnspan=2, sticky="nsew")

output_text = scrolledtext.ScrolledText(
    output_frame, 
    width=90, 
    height=15,
    font=("Courier", 10),
    wrap=tk.WORD
)
output_text.pack(fill=tk.BOTH, expand=True)

# Image Display
image_label = tk.Label(app, text="📷 Destination image will appear here", bg="#f0f0f0", height=200)
image_label.grid(row=15, column=0, columnspan=2, padx=20, pady=10, sticky="ew")

# Configure grid weights for resizing
app.grid_rowconfigure(4, weight=1)
app.grid_columnconfigure(0, weight=1)

# Global variables
current_itinerary = None
current_image_url = None
current_destination = None
photo_img = None

# Footer
footer_label = tk.Label(
    app, 
    text="", 
    font=("Arial", 8),
    fg="gray"
)
footer_label.grid(row=6, column=0, columnspan=2, pady=10)

app.mainloop()
