from datetime import datetime
import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.sql import func
import requests

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DB_URL', 'sqlite:///site.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

OPENWEATHER_API_KEY = os.getenv('OPENWEATHER_API_KEY', '')

db = SQLAlchemy(app)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False, default=0.0)
    image_url = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True)

class MonthlyOffer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    month = db.Column(db.String(7), nullable=False)  # YYYY-MM
    promo_text = db.Column(db.String(255))
    promo_price = db.Column(db.Float, nullable=True)
    product = db.relationship('Product', backref='offers')

class News(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=func.current_date())
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    image_url = db.Column(db.String(255), nullable=True)

class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

def get_weather(city='Guayaquil,EC'):
    """Obtiene clima actual. Usa OpenWeather si hay API key; si no, Open‑Meteo."""
    if OPENWEATHER_API_KEY:
        try:
            url = 'https://api.openweathermap.org/data/2.5/weather'
            params = {'q': city, 'appid': OPENWEATHER_API_KEY, 'units': 'metric', 'lang': 'es'}
            r = requests.get(url, params=params, timeout=10)
            r.raise_for_status()
            data = r.json()
            return {'ok': True, 'source': 'openweather', 'data': {'ciudad': data.get('name', city), 'temp': data['main']['temp'], 'humedad': data['main']['humidity'], 'viento': data['wind']['speed'], 'descripcion': data['weather'][0]['description'].capitalize()}}
        except Exception:
            pass
    try:
        lat, lon = -2.19, -79.88  # Guayaquil
        url = f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code&timezone=auto'
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        c = r.json().get('current', {})
        code = int(c.get('weather_code', 0))
        desc = WEATHER_CODE_MAP.get(code, ('Condición no disponible', ''))[0]
        return {'ok': True, 'source': 'open-meteo', 'data': {'ciudad': 'Guayaquil', 'temp': c.get('temperature_2m', 0), 'humedad': c.get('relative_humidity_2m', 0), 'viento': c.get('wind_speed_10m', 0), 'descripcion': desc}}
    except Exception as e:
        return {'ok': False, 'error': str(e), 'data': None}

WEATHER_CODE_MAP = {0:('Despejado','☀️'),1:('Mayormente despejado','🌤️'),2:('Parcialmente nublado','⛅'),3:('Nublado','☁️'),45:('Niebla','🌫️'),48:('Escarcha','🌫️'),51:('Llovizna ligera','🌦️'),53:('Llovizna','🌦️'),55:('Llovizna intensa','🌧️'),61:('Lluvia ligera','🌦️'),63:('Lluvia','🌧️'),65:('Lluvia intensa','🌧️'),71:('Nieve ligera','❄️'),73:('Nieve','❄️'),75:('Nieve intensa','❄️'),80:('Chubascos ligeros','🌦️'),81:('Chubascos','🌧️'),82:('Chubascos fuertes','🌧️'),95:('Tormenta','⛈️'),96:('Tormenta con granizo','⛈️'),99:('Tormenta fuerte con granizo','⛈️')}

from flask import render_template

@app.route('/')
def home():
    latest_news = News.query.order_by(News.date.desc()).limit(3).all()
    return render_template('home.html', latest_news=latest_news)

@app.route('/empresa')
def empresa():
    return render_template('empresa.html')

@app.route('/productos')
def productos():
    products = Product.query.filter_by(is_active=True).all()
    return render_template('productos.html', products=products)

@app.route('/ofertas')
def ofertas():
    current = datetime.utcnow().strftime('%Y-%m')
    offers = MonthlyOffer.query.filter_by(month=current).all()
    return render_template('ofertas.html', offers=offers)

@app.route('/localizacion')
def localizacion():
    return render_template('localizacion.html')

@app.route('/contacto', methods=['GET','POST'])
def contacto():
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        email = request.form.get('email','').strip()
        message = request.form.get('message','').strip()
        if not name or not email or not message:
            flash('Completa todos los campos', 'danger')
            return redirect(url_for('contacto'))
        cm = ContactMessage(name=name, email=email, message=message)
        db.session.add(cm)
        db.session.commit()
        flash('Mensaje guardado. ¡Gracias por escribirnos!', 'success')
        return redirect(url_for('contacto'))
    return render_template('contacto.html')

@app.route('/noticias')
def noticias():
    news = News.query.order_by(News.date.desc()).all()
    return render_template('noticias.html', news=news)

@app.route('/clima')
def clima():
    city = request.args.get('city', 'Guayaquil,EC')
    result = get_weather(city=city)
    return render_template('clima.html', result=result, city=city)

@app.route('/api/clima')
def api_clima():
    city = request.args.get('city', 'Guayaquil,EC')
    return jsonify(get_weather(city))

@app.cli.command('init-db')
def init_db():
    """flask init-db"""
    db.create_all()
    if Product.query.count() == 0:
        p1 = Product(name='Cemento Portland 50kg', description='Bolsa de cemento', price=10.99, image_url='/static/img/producto1.png')
        p2 = Product(name='Arena fina m3', description='Arena lavada', price=22.50, image_url='/static/img/producto2.png')
        p3 = Product(name='Bloque de hormigón', description='Bloque 15x20x40', price=0.85, image_url='/static/img/producto3.png')
        db.session.add_all([p1,p2,p3]); db.session.commit()
        current = datetime.utcnow().strftime('%Y-%m')
        db.session.add(MonthlyOffer(product_id=p1.id, month=current, promo_text='10% de descuento', promo_price=9.89))
        db.session.add_all([
            News(title='Inauguramos nueva bodega', content='Aumentamos capacidad de almacenamiento para servirte mejor.', image_url='/static/img/news1.jpg'),
            News(title='Nueva línea de pintura', content='Colores premium para interiores y exteriores.', image_url='/static/img/news2.jpg')
        ])
        db.session.commit()
        print('BD inicializada.')
    else:
        print('BD ya contenía datos.')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
