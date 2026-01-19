import requests
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from io import BytesIO


UNSPLASH_ACCESS_KEY = '1mCHyRnH_wWPwkA6xRCwvF976gVcK3flxXVgBnH1y58'  # Get from https://unsplash.com/developers


def get_wikipedia_attractions(destination, limit=10):
    """Fetch tourist attractions from Wikipedia with error handling"""
    try:
        search_url = "https://en.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "list": "search",
            "srsearch": f"tourist attractions in {destination}",
            "format": "json",
            "utf8": 1
        }
        
        response = requests.get(search_url, params=params, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        
        if "query" not in data or "search" not in data["query"]:
            print(f"⚠️ No Wikipedia results found for {destination}")
            return []

        attractions = []
        for result in data["query"]["search"][:limit]:
            title = result["title"]
            
            # Fetch summary with error handling
            try:
                summary_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title.replace(' ', '_')}"
                summary_res = requests.get(summary_url, timeout=10)
                
                if summary_res.status_code == 200:
                    summary_data = summary_res.json()
                    description = summary_data.get("extract", "No description available.")
                    attractions.append({
                        "title": title,
                        "description": description
                    })
                    print(f"✓ Fetched: {title}")
                else:
                    print(f"⚠️ Skipped: {title} (Status: {summary_res.status_code})")
                    
            except Exception as e:
                print(f"⚠️ Error fetching {title}: {str(e)}")
                continue
                
        return attractions
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching Wikipedia data: {str(e)}")
        return []
    except ValueError as e:
        print(f"❌ Error parsing Wikipedia JSON: {str(e)}")
        return []


def get_unsplash_image(destination):
    """Fetch destination image from Unsplash with error handling"""
    try:
        url = "https://api.unsplash.com/search/photos"
        params = {
            "query": destination,
            "client_id": UNSPLASH_ACCESS_KEY,
            "per_page": 1
        }
        
        response = requests.get(url, params=params, timeout=10)
        
        # Check if API key is valid
        if response.status_code == 401:
            print("⚠️ Invalid Unsplash API key. Image will be skipped.")
            return None
            
        response.raise_for_status()
        data = response.json()
        
        if data.get("results") and len(data["results"]) > 0:
            print(f"✓ Image found for {destination}")
            return data["results"][0]["urls"]["regular"]
        else:
            print(f"⚠️ No image found for {destination}")
            return None
            
    except Exception as e:
        print(f"⚠️ Error fetching image: {str(e)}")
        return None


def create_itinerary(destination, num_days):
    """Create day-by-day itinerary"""
    print(f"\n🔍 Fetching attractions for {destination}...")
    attractions = get_wikipedia_attractions(destination, limit=num_days * 2)
    
    if not attractions:
        print("\n⚠️ Warning: No attractions found. Using placeholder data.")
        # Create placeholder attractions
        attractions = [
            {
                "title": f"Attraction {i+1} in {destination}",
                "description": f"Explore this wonderful location in {destination}."
            }
            for i in range(num_days * 2)
        ]
    
    itinerary = {}
    for day in range(1, num_days + 1):
        items_today = attractions[(day - 1) * 2:day * 2]
        if not items_today:  # If not enough attractions
            items_today = [{
                "title": f"Free Day in {destination}",
                "description": "Explore the city at your own pace."
            }]
        itinerary[f"Day {day}"] = items_today
        
    return itinerary


def export_to_pdf(destination, itinerary, image_url):
    """Export itinerary to PDF"""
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
                print("📥 Downloading image...")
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
                print("✓ Image added to PDF")
            except Exception as e:
                print(f"⚠️ Could not add image: {str(e)}")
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
                
                # Title
                c.drawString(margin + 10, y, f"• {title}")
                y -= 15

                # Description - split long text
                lines = split_text(desc, width - 2 * margin - 20, c)
                for line in lines:
                    if y < 100:
                        c.showPage()
                        y = height - margin
                    c.drawString(margin + 20, y, line)
                    y -= 12

                y -= 10

        c.save()
        print(f"\n✅ PDF saved as: {file_name}")
        
    except Exception as e:
        print(f"❌ Error creating PDF: {str(e)}")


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


# === Main Program ===
if __name__ == "__main__":
    print("=" * 60)
    print("         TRAVEL ITINERARY GENERATOR")
    print("=" * 60)
    
    try:
        destination = input("\nEnter your destination: ").strip()
        if not destination:
            print("❌ Destination cannot be empty!")
            exit()
            
        num_days = int(input("Enter number of days (1-14): "))
        if num_days < 1 or num_days > 14:
            print("❌ Please enter a number between 1 and 14")
            exit()

        print("\n" + "=" * 60)
        
        # Create itinerary
        itinerary = create_itinerary(destination, num_days)
        
        # Get image
        print("\n🖼️ Fetching destination image...")
        img_url = get_unsplash_image(destination)

        # Display itinerary
        print("\n" + "=" * 60)
        print("YOUR ITINERARY:")
        print("=" * 60)
        
        for day, activities in itinerary.items():
            print(f"\n📅 {day}:")
            for a in activities:
                desc_preview = a['description'][:150] + "..." if len(a['description']) > 150 else a['description']
                print(f"   • {a['title']}")
                print(f"     {desc_preview}")

        # Export to PDF
        print("\n" + "=" * 60)
        print("📄 Generating PDF...")
        export_to_pdf(destination, itinerary, img_url)
        print("=" * 60)
        
    except ValueError:
        print("❌ Invalid input! Please enter a valid number for days.")
    except KeyboardInterrupt:
        print("\n\n❌ Program cancelled by user.")
    except Exception as e:
        print(f"\n❌ An unexpected error occurred: {str(e)}")
