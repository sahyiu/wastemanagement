from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'

class WasteData(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    barangay = db.Column(db.String(100), nullable=False)
    date_recorded = db.Column(db.DateTime, default=datetime.utcnow)
    total_waste = db.Column(db.Float, nullable=False)
    recyclable = db.Column(db.Float, nullable=False)
    disposed = db.Column(db.Float, nullable=False)
    image_path = db.Column(db.String(255))
    
    @property
    def recyclable_percentage(self):
        if self.total_waste > 0:
            return round((self.recyclable / self.total_waste) * 100, 2)
        return 0
    
    @property
    def disposed_percentage(self):
        if self.total_waste > 0:
            return round((self.disposed / self.total_waste) * 100, 2)
        return 0
    
    def __repr__(self):
        return f'<WasteData {self.barangay} - {self.date_recorded}>'