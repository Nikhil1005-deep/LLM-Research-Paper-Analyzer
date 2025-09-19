import os
import PyMuPDF
from flask import Flask, render_template, request, redirect
from openai import OpenAI
from dotenv import load_dotenv
from database import connect_db

load_dotenv()
app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'papers'
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# --- PDF Processing Function ---
def extract_text_from_pdf(pdf_path):
    try:
        doc = PyMuPDF.open(pdf_path)
        text = ""
        for page in doc:
            text += page.get_text()
        return text
    except Exception as e:
        print(f"Error extracting PDF: {e}")
        return None

# --- LLM Functions (Prompt Engineering is Key!) ---
def summarize_paper_content(content):
    prompt = f"""
    Please provide a concise summary of the following research paper content.
    The summary should include:
    1. Key findings and main contributions.
    2. Research methodology and results.
    
    Paper Content:
    {content[:8000]}  # Truncate content for API limits
    """
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"Error with LLM summarization: {e}"

def analyze_research_gaps(content):
    prompt = f"""
    Analyze the following research paper content and identify potential research gaps and future work opportunities.
    Highlight:
    1. Limitations in the current study.
    2. Unexplored areas and opportunities.
    3. Suggestions for future work based on the paper's findings.

    Paper Content:
    {content[:8000]}  # Truncate content for API limits
    """
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"Error with LLM gap analysis: {e}"

# --- Flask Routes ---
@app.route('/')
def index():
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, authors FROM papers")
    papers = cursor.fetchall()
    conn.close()
    return render_template('index.html', papers=papers)

@app.route('/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
    if file:
        filename = file.filename
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        # 1. Extract Content
        full_text = extract_text_from_pdf(filepath)
        if not full_text:
            return jsonify({"error": "Could not extract text from PDF."}), 500

        # Extract metadata (simple approach)
        lines = full_text.split('\n')
        title = lines[0].strip() if lines else "Unknown Title"
        authors = lines[1].strip() if len(lines) > 1 else "Unknown Authors"
        
        # 2. LLM Summarization
        summary = summarize_paper_content(full_text)
        
        # 3. LLM Gap Analysis
        gaps = analyze_research_gaps(full_text)

        # Store in database
        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO papers (title, authors, summary, gaps, filename, content) VALUES (?, ?, ?, ?, ?, ?)",
                       (title, authors, summary, gaps, filename, full_text))
        conn.commit()
        conn.close()

        return redirect('/')

@app.route('/paper/<int:paper_id>')
def get_paper_details(paper_id):
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM papers WHERE id = ?", (paper_id,))
    paper = cursor.fetchone()
    conn.close()
    if paper:
        return render_template(
            'paper_details.html',
            title=paper[1],
            authors=paper[2],
            summary=paper[3],
            gaps=paper[4]
        )
    return "Paper not found", 404

@app.route('/search')
def search():
    q = request.args.get('q', '')
    area = request.args.get('area', '')
    conn = connect_db()
    cursor = conn.cursor()
    query = "SELECT id, title, authors FROM papers WHERE (title LIKE ? OR authors LIKE ? OR summary LIKE ?)"
    params = [f'%{q}%', f'%{q}%', f'%{q}%']
    if area:
        query += " AND research_area LIKE ?"
        params.append(f'%{area}%')
    cursor.execute(query, params)
    papers = cursor.fetchall()
    conn.close()
    return render_template('index.html', papers=papers)

@app.route('/compare', methods=['POST'])
def compare_papers():
    paper_ids = request.form.getlist('paper_ids')
    conn = connect_db()
    cursor = conn.cursor()
    placeholders = ','.join('?' for _ in paper_ids)
    cursor.execute(f"SELECT id, title, gaps FROM papers WHERE id IN ({placeholders})", paper_ids)
    papers = cursor.fetchall()
    conn.close()
    return render_template('compare.html', papers=papers)

if __name__ == '__main__':
    app.run(debug=True)