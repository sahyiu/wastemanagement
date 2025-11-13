from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import os
import json
from models import db, WasteData, User
from ai_analyzer import WasteAnalyzer

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///waste_management.db'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
analyzer = WasteAnalyzer()

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Create database tables and default user
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        default_user = User(username='admin', email='admin@waste.com')
        default_user.set_password('admin123')
        db.session.add(default_user)
        db.session.commit()
        print("✓ Default admin user created")

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully', 'success')
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Get recent waste data
    recent_data = WasteData.query.order_by(WasteData.date_recorded.desc()).limit(7).all()
    
    # Calculate statistics
    total_waste = sum([d.total_waste for d in recent_data])
    total_recycled = sum([d.recyclable for d in recent_data])
    
    # Prepare chart data
    chart_data = []
    for data in reversed(recent_data):
        chart_data.append({
            'date': data.date_recorded.strftime('%a'),
            'amount': data.total_waste
        })
    
    stats = {
        'total_waste': total_waste,
        'recycled': total_recycled,
        'non_recycled': total_waste - total_recycled
    }
    
    return render_template('dashboard.html', stats=stats, chart_data=chart_data)

@app.route('/upload', methods=['POST'])
def upload_image():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type. Please upload PNG, JPG, JPEG, or GIF'}), 400
    
    try:
        # Secure filename and save
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{filename}"
        
        # Create upload folder if needed
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        file.save(filepath)
        print(f"✓ File saved: {filepath}")
        
        # Analyze image using AI
        analysis = analyzer.analyze_waste(filepath)
        
        # Check if analysis was successful
        if analysis is None:
            # Delete the uploaded file since it's not valid waste image
            os.remove(filepath)
            return jsonify({
                'error': 'Image validation failed',
                'message': 'The uploaded image does not appear to contain waste materials. Please upload a clear photo of waste items.'
            }), 400
        
        # Save to database only if analysis succeeded
        waste_data = WasteData(
            barangay=analysis['location'],
            total_waste=analysis['total_weight'],
            recyclable=analysis['recyclable_weight'],
            disposed=analysis['disposed_weight'],
            image_path=filename
        )
        db.session.add(waste_data)
        db.session.commit()
        
        print(f"✓ Data saved to database: ID={waste_data.id}")
        
        return jsonify({
            'success': True,
            'analysis': analysis,
            'message': 'Image analyzed successfully'
        })
        
    except Exception as e:
        print(f"✗ Error in upload: {str(e)}")
        # Clean up file if it exists
        if 'filepath' in locals() and os.path.exists(filepath):
            os.remove(filepath)
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/reports')
def reports():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Get filter parameters
    barangay = request.args.get('barangay', 'all')
    date_range = request.args.get('date_range', '6months')
    waste_type = request.args.get('waste_type', 'all')
    
    # Calculate date range
    end_date = datetime.now()
    if date_range == '1month':
        start_date = end_date - timedelta(days=30)
    elif date_range == '3months':
        start_date = end_date - timedelta(days=90)
    else:  # 6months
        start_date = end_date - timedelta(days=180)
    
    # Query data
    query = WasteData.query.filter(WasteData.date_recorded >= start_date)
    
    if barangay != 'all':
        query = query.filter(WasteData.barangay == barangay)
    
    data = query.all()
    
    # Calculate statistics
    total_reports = len(data)
    total_waste = sum([d.total_waste for d in data])
    total_recyclable = sum([d.recyclable for d in data])
    avg_recyclable_pct = (total_recyclable / total_waste * 100) if total_waste > 0 else 0
    
    # Find most active barangay
    barangay_counts = {}
    for d in data:
        barangay_counts[d.barangay] = barangay_counts.get(d.barangay, 0) + 1
    most_active = max(barangay_counts.items(), key=lambda x: x[1])[0] if barangay_counts else 'N/A'
    
    # Prepare chart data
    monthly_data = {}
    for d in data:
        month = d.date_recorded.strftime('%B')
        if month not in monthly_data:
            monthly_data[month] = 0
        monthly_data[month] += d.total_waste
    
    chart_data = [{'month': k, 'amount': v} for k, v in monthly_data.items()]
    
    stats = {
        'total_reports': total_reports,
        'avg_recyclable_pct': round(avg_recyclable_pct),
        'most_active': most_active
    }
    
    # Get unique barangays
    barangays = db.session.query(WasteData.barangay).distinct().all()
    barangays = [b[0] for b in barangays]
    
    return render_template('reports.html', 
                         stats=stats, 
                         data=data, 
                         chart_data=chart_data,
                         barangays=barangays)

@app.route('/manage')
def manage():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    all_data = WasteData.query.order_by(WasteData.date_recorded.desc()).all()
    return render_template('manage.html', data=all_data)

@app.route('/delete/<int:id>')
def delete_record(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    record = WasteData.query.get_or_404(id)
    
    # Delete image file if exists
    if record.image_path:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], record.image_path)
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
                print(f"✓ Deleted image file: {filepath}")
            except Exception as e:
                print(f"✗ Error deleting file: {e}")
    
    db.session.delete(record)
    db.session.commit()
    
    print(f"✓ Deleted record ID={id} from database")
    flash('Record deleted successfully', 'success')
    return redirect(url_for('manage'))

@app.route('/clear-all-data')
def clear_all_data():
    """Emergency endpoint to clear all waste data (for testing)"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    try:
        # Delete all records
        num_deleted = WasteData.query.delete()
        db.session.commit()
        
        # Delete all uploaded files
        upload_folder = app.config['UPLOAD_FOLDER']
        if os.path.exists(upload_folder):
            for filename in os.listdir(upload_folder):
                filepath = os.path.join(upload_folder, filename)
                try:
                    os.remove(filepath)
                except Exception as e:
                    print(f"Error deleting {filename}: {e}")
        
        flash(f'Successfully cleared {num_deleted} records and all uploaded files', 'success')
    except Exception as e:
        flash(f'Error clearing data: {str(e)}', 'error')
    
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)