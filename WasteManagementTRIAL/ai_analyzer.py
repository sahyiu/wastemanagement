import cv2
import numpy as np
from PIL import Image
import random

class WasteAnalyzer:
    """
    Enhanced waste analyzer with proper image validation.
    
    IMPORTANT NOTES:
    1. This is still a SIMULATED analyzer for demonstration purposes
    2. For production, integrate actual ML models (YOLO, ResNet, etc.)
    3. Current version validates that images look like waste before generating data
    """
    
    def __init__(self):
        self.waste_categories = ['Plastic', 'Paper', 'Metal', 'Glass', 'Organic']
        self.barangays = ['Molino7', 'Molino8', 'Molino9', 'Salawag', 'Zapote']
        
        # Minimum thresholds for waste detection
        self.min_objects = 3  # Minimum number of distinct objects
        self.min_edges = 500  # Minimum edge pixels for waste-like features
    
    def analyze_waste(self, image_path):
        """
        Analyze waste image with validation.
        Returns None if image doesn't appear to contain waste.
        """
        try:
            # Load image
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError("Could not load image")
            
            # Validate image dimensions
            height, width, channels = img.shape
            if height < 100 or width < 100:
                print("Image too small for analysis")
                return None
            
            # Check if image looks like it contains waste/objects
            if not self._validate_waste_content(img):
                print("Image does not appear to contain waste materials")
                return None
            
            # Simulate waste detection
            analysis_result = self._simulate_waste_detection(img)
            
            return analysis_result
            
        except Exception as e:
            print(f"Error analyzing image: {str(e)}")
            return None
    
    def _validate_waste_content(self, img):
        """
        Validate that image likely contains waste/objects.
        This is a heuristic check - not perfect but better than nothing.
        
        Returns True if image appears to contain objects/waste.
        """
        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Detect edges
        edges = cv2.Canny(gray, 50, 150)
        edge_pixel_count = np.sum(edges > 0)
        
        # Find contours (potential objects)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter contours by size (remove very small noise)
        significant_contours = [c for c in contours if cv2.contourArea(c) > 100]
        
        # Calculate color variance (waste images typically have varied colors)
        color_std = np.std(img, axis=(0, 1)).mean()
        
        # Validation criteria
        has_enough_edges = edge_pixel_count > self.min_edges
        has_enough_objects = len(significant_contours) > self.min_objects
        has_color_variance = color_std > 15  # Images with objects have color variation
        
        # Calculate image complexity (entropy)
        hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
        hist = hist.flatten() / hist.sum()
        entropy = -np.sum(hist * np.log2(hist + 1e-7))
        has_complexity = entropy > 4.0  # Waste images are usually complex
        
        print(f"Validation metrics: edges={edge_pixel_count}, objects={len(significant_contours)}, "
              f"color_std={color_std:.2f}, entropy={entropy:.2f}")
        
        # Image passes validation if it meets most criteria
        validation_score = sum([
            has_enough_edges,
            has_enough_objects,
            has_color_variance,
            has_complexity
        ])
        
        return validation_score >= 2  # Require at least 2 out of 4 criteria
    
    def _simulate_waste_detection(self, img):
        """
        Simulate waste detection using image features.
        
        NOTE: This still generates simulated data, but only AFTER 
        validating the image contains waste-like content.
        """
        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Calculate brightness to estimate waste amount
        brightness = np.mean(gray)
        
        # Detect edges to count objects
        edges = cv2.Canny(gray, 50, 150)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter significant contours
        significant_contours = [c for c in contours if cv2.contourArea(c) > 100]
        num_objects = len(significant_contours)
        
        # Base weight on actual image features
        # More objects and darker images (more waste) = higher weight
        base_weight = 500 + (num_objects * 15) + ((255 - brightness) * 3)
        total_weight = round(base_weight + random.uniform(-50, 50), 2)
        
        # Ensure minimum weight
        total_weight = max(total_weight, 300.0)
        
        # Simulate recyclable percentage (40-70%)
        recyclable_pct = random.uniform(0.40, 0.70)
        recyclable_weight = round(total_weight * recyclable_pct, 2)
        disposed_weight = round(total_weight - recyclable_weight, 2)
        
        # Classify waste types based on image features
        waste_types = self._classify_waste_by_color(img)
        
        # Random barangay (in production, use GPS or user selection)
        location = random.choice(self.barangays)
        
        return {
            'total_weight': total_weight,
            'recyclable_weight': recyclable_weight,
            'disposed_weight': disposed_weight,
            'recyclable_percentage': round(recyclable_pct * 100, 2),
            'waste_types': waste_types,
            'object_count': min(num_objects, 50),
            'location': location,
            'confidence': random.uniform(0.75, 0.92)
        }
    
    def _classify_waste_by_color(self, img):
        """Classify waste types based on dominant colors"""
        img_small = cv2.resize(img, (100, 100))
        img_rgb = cv2.cvtColor(img_small, cv2.COLOR_BGR2RGB)
        pixels = img_rgb.reshape(-1, 3)
        
        waste_types = {}
        
        for pixel in pixels[::10]:
            r, g, b = pixel
            
            if g > r and g > b and g > 80:
                waste_types['Organic'] = waste_types.get('Organic', 0) + 1
            elif b > r and b > g and b > 80:
                waste_types['Plastic'] = waste_types.get('Plastic', 0) + 1
            elif r > 150 and g > 150 and b > 150:
                waste_types['Paper'] = waste_types.get('Paper', 0) + 1
            elif r < 50 and g < 50 and b < 50:
                waste_types['Metal'] = waste_types.get('Metal', 0) + 1
            else:
                waste_types['Glass'] = waste_types.get('Glass', 0) + 1
        
        sorted_types = sorted(waste_types.items(), key=lambda x: x[1], reverse=True)
        return [t[0] for t in sorted_types[:3]]
    
    def optimize_collection_route(self, bin_locations):
        """Optimize waste collection routes"""
        if not bin_locations:
            return []
        
        route = []
        remaining = bin_locations.copy()
        current = remaining.pop(0)
        route.append(current)
        
        while remaining:
            nearest = min(remaining, key=lambda x: self._distance(current, x))
            route.append(nearest)
            remaining.remove(nearest)
            current = nearest
        
        return route
    
    def _distance(self, point1, point2):
        """Calculate Euclidean distance"""
        return ((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)**0.5