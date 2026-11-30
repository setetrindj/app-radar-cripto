import ccxt
import pandas as pd
import ta
import json
from datetime import datetime

MONEDAS = [
    'BTC/USDT', 'ETH/USDT', 'VELVET/USDT', 'H/USDT', 
    'US/USDT', 'AVAX/USDT', 'LINK/USDT', 'SOL/USDT'
]
TEMPORALIDADES = ['15m', '30m', '1h', '4h']

gate = ccxt.gateio()
mexc = ccxt.mexc()

resultados = {
    "actualizado": datetime.utcnow().strftime("%H:%M UTC"),
    "datos": {}
}

for tf in TEMPORALIDADES:
    resultados["datos"][tf] = []
    for par in MONEDAS:
        velas = None
        fuente = ""
        # Intentar Gate.io y luego MEXC
        for nombre, ex in [("Gate.io", gate), ("MEXC", mexc)]:
            try:
                velas = ex.fetch_ohlcv(par, timeframe=tf, limit=210)
                if velas and len(velas) > 30:
                    fuente = nombre
                    break
            except Exception:
                continue
        
        if not velas or len(velas) <= 30:
            resultados["datos"][tf].append({"par": par, "error": "No disponible en Gate/MEXC"})
            continue

        df = pd.DataFrame(velas, columns=['time', 'open', 'high', 'low', 'close', 'vol'])
        df['rsi'] = ta.momentum.RSIIndicator(df['close'], window=14).rsi()
        adx_ind = ta.trend.ADXIndicator(df['high'], df['low'], df['close'], window=14)
        df['adx'] = adx_ind.adx()
        df['+di'] = adx_ind.adx_pos()
        df['-di'] = adx_ind.adx_neg()
        df['ema200'] = ta.trend.EMAIndicator(df['close'], window=200).ema_indicator()

        ultima = df.iloc[-2]
        precio = float(ultima['close'])
        rsi = float(ultima['rsi'])
        adx = float(ultima['adx'])
        alcista = bool(ultima['+di'] > ultima['-di'])
        sobre_ema = bool(precio > ultima['ema200'])

        estado = "😴 Sin señal fuerte (Esperar)"
        clase = ""
        if adx > 25 and alcista and sobre_ema and 40 <= rsi <= 52:
            estado = "🟢 COMPRA EN RETROCESO (Tendencia Alcista)"
            clase = "bull"
        elif adx > 25 and alcista and sobre_ema and rsi >= 65:
            estado = "🚀 IMPULSO ALCISTA FUERTE"
            clase = "bull"
        elif adx > 25 and not alcista and not sobre_ema and 48 <= rsi <= 60:
            estado = "🔴 VENTA EN REBOTE (Tendencia Bajista)"
            clase = "bear"
        elif adx <= 25 and rsi <= 28:
            estado = "⚡ SOBREVENTA EXTREMA EN RANGO"
            clase = "warn"
        elif adx <= 25 and rsi >= 72:
            estado = "⚠️ SOBRECOMPRA EXTREMA EN RANGO"
            clase = "warn"

        resultados["datos"][tf].append({
            "par": par,
            "fuente": fuente,
            "precio": precio,
            "rsi": round(rsi, 1),
            "adx": round(adx, 1),
            "sobre_ema": sobre_ema,
            "estado": estado,
            "clase": clase
        })

with open("datos.json", "w", encoding="utf-8") as f:
    json.dump(resultados, f, ensure_ascii=False, indent=2)
  
