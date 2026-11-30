import os
import ccxt
import pandas as pd
import ta
import json
import requests
from datetime import datetime

MONEDAS = [
    'BTC/USDT', 'ETH/USDT', 'VELVET/USDT', 'H/USDT', 
    'US/USDT', 'AVAX/USDT', 'LINK/USDT', 'SOL/USDT'
]
TEMPORALIDADES = ['15m', '30m', '1h', '4h']

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

gate = ccxt.gate()
mexc = ccxt.mexc()

resultados = {
    "actualizado": datetime.utcnow().strftime("%H:%M UTC"),
    "datos": {}
}

alertas_telegram = ""

for tf in TEMPORALIDADES:
    resultados["datos"][tf] = []
    for par in MONEDAS:
        velas = None
        fuente = ""
        for nombre, ex in [("Gate.io", gate), ("MEXC", mexc)]:
            try:
                velas = ex.fetch_ohlcv(par, timeframe=tf, limit=210)
                if velas and len(velas) > 30:
                    fuente = nombre
                    break
            except Exception:
                continue
        
        if not velas or len(velas) <= 30:
            resultados["datos"][tf].append({"par": par, "error": "No disponible"})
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

        estado = "😴 Sin señal clara (Esperar)"
        clase = ""
        accion = None

        if adx > 25 and alcista and sobre_ema and 40 <= rsi <= 52:
            estado = "🟢 COMPRAR (Retroceso en Tendencia Alcista)"
            clase = "bull"
            accion = "COMPRAR 🟢"
        elif adx > 25 and alcista and sobre_ema and rsi >= 65:
            estado = "🚀 COMPRAR / IMPULSO ALCISTA FUERTE"
            clase = "bull"
            accion = "COMPRAR (Impulso) 🚀"
        elif adx <= 25 and rsi <= 28:
            estado = "⚡ COMPRAR EN REBOTE (Sobreventa Extrema)"
            clase = "bull"
            accion = "COMPRAR (Sobreventa) ⚡"
        elif adx > 25 and not alcista and not sobre_ema and 48 <= rsi <= 60:
            estado = "🔴 VENDER (Rebote en Tendencia Bajista)"
            clase = "bear"
            accion = "VENDER 🔴"
        elif adx > 25 and not alcista and not sobre_ema and rsi <= 35:
            estado = "🔻 VENDER / CAÍDA FUERTE CON TENDENCIA"
            clase = "bear"
            accion = "VENDER (Caída fuerte) 🔻"
        elif adx <= 25 and rsi >= 72:
            estado = "⚠️ VENDER / TOMAR GANANCIAS (Sobrecompra Extrema)"
            clase = "warn"
            accion = "VENDER (Sobrecompra) ⚠️"

        velas_grafica = []
        for _, fila in df.tail(60).iterrows():
            velas_grafica.append({
                "time": int(fila['time'] / 1000),
                "open": float(fila['open']),
                "high": float(fila['high']),
                "low": float(fila['low']),
                "close": float(fila['close'])
            })

        if tf == '30m' and accion:
            alertas_telegram += f"🪙 *{par}* (${precio:.5f})\n• Acción: *{accion}*\n• RSI: {rsi:.1f} | ADX: {adx:.1f}\n\n"

        resultados["datos"][tf].append({
            "par": par,
            "fuente": fuente,
            "precio": precio,
            "rsi": round(rsi, 1),
            "adx": round(adx, 1),
            "sobre_ema": sobre_ema,
            "estado": estado,
            "clase": clase,
            "velas": velas_grafica
        })

with open("datos.json", "w", encoding="utf-8") as f:
    json.dump(resultados, f, ensure_ascii=False)

if alertas_telegram and TOKEN and CHAT_ID:
    url = f"https://telegram.org{TOKEN}/sendMessage"
    mensaje = f"🚨 *ALERTA COMPRA / VENTA (30m)*\n\n" + alertas_telegram
    requests.post(url, data={"chat_id": CHAT_ID, "text": mensaje, "parse_mode": "Markdown"})
