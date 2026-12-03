"""Data and decision model, independent of Streamlit."""
from io import BytesIO
import math
import pandas as pd

SCHEMA = {
    'PERGERAKAN_STOK': ['Tanggal','Stok_Awal_L','Susu_Masuk_L','Kebutuhan_L','Susu_Terpenuhi_L','Stockout_L','Susu_Expired_L','Stok_Akhir_L','Status'],
    'TRANSAKSI_PEMAKAIAN': ['Tanggal','Kebutuhan_Aktual_Dummy_L'],
    'TRANSAKSI_PEMBELIAN': ['Tanggal_Pembelian','Jumlah_Dibeli_L','Harga_per_L_Rp'],
    'MASTER_PARAMETER': ['Parameter','Nilai'],
}
DATE_COLS = {'PERGERAKAN_STOK':'Tanggal','TRANSAKSI_PEMAKAIAN':'Tanggal','TRANSAKSI_PEMBELIAN':'Tanggal_Pembelian'}
NUM_COLS = {
    'PERGERAKAN_STOK': [c for c in SCHEMA['PERGERAKAN_STOK'] if c.endswith('_L')],
    'TRANSAKSI_PEMAKAIAN':['Kebutuhan_Aktual_Dummy_L'],
    'TRANSAKSI_PEMBELIAN':['Jumlah_Dibeli_L','Harga_per_L_Rp'],
}
DEFAULTS = {'Periode pembelian':2,'Kapasitas penyimpanan':70,'Batas anggaran pembelian':1000000,'Masa penggunaan maksimum':2}

def load_workbook_data(file_bytes):
    frames = {}
    warnings = []
    with pd.ExcelFile(BytesIO(file_bytes), engine='openpyxl') as book:
        missing = set(SCHEMA) - set(book.sheet_names)
        if missing:
            raise ValueError('Sheet belum tersedia: ' + ', '.join(sorted(missing)))
        for sheet, columns in SCHEMA.items():
            df = book.parse(sheet).dropna(how='all').copy()
            df.columns = df.columns.astype(str).str.strip()
            missing = set(columns) - set(df.columns)
            if missing:
                raise ValueError(f'{sheet}: kolom belum tersedia: ' + ', '.join(sorted(missing)))
            if df.empty:
                raise ValueError(f'{sheet}: tidak ada data.')
            if sheet in DATE_COLS:
                date_col = DATE_COLS[sheet]
                df[date_col] = pd.to_datetime(df[date_col], errors='coerce').dt.normalize()
                if df[date_col].isna().any():
                    raise ValueError(f'{sheet}: terdapat tanggal kosong atau tidak valid.')
                for col in NUM_COLS[sheet]:
                    df[col] = pd.to_numeric(df[col], errors='coerce')
                    if df[col].isna().any() or not df[col].map(math.isfinite).all() or (df[col] < 0).any():
                        raise ValueError(f'{sheet}: {col} harus berupa angka nonnegatif yang terisi.')
                df = df.sort_values(date_col, kind='stable').reset_index(drop=True)
                if sheet != 'TRANSAKSI_PEMBELIAN' and df[date_col].duplicated().any():
                    raise ValueError(f'{sheet}: ditemukan tanggal ganda pada data harian.')
            frames[sheet] = df
    movement = frames['PERGERAKAN_STOK']
    usage = frames['TRANSAKSI_PEMAKAIAN']
    purchases = frames['TRANSAKSI_PEMBELIAN']
    purchases['Total_Biaya_Rp'] = purchases['Jumlah_Dibeli_L'] * purchases['Harga_per_L_Rp']
    master = frames['MASTER_PARAMETER']
    if master['Parameter'].astype(str).str.strip().duplicated().any():
        raise ValueError('MASTER_PARAMETER: nama parameter ganda.')
    params = dict(zip(master['Parameter'].astype(str).str.strip(), master['Nilai']))
    for name, default in DEFAULTS.items():
        if name not in params:
            params[name] = default
            warnings.append(f'Parameter {name} tidak tersedia; menggunakan nilai bawaan {default}.')
        try:
            val = float(params[name])
        except (ValueError,TypeError):
            raise ValueError(f'MASTER_PARAMETER: {name} harus berupa angka.')
        if not math.isfinite(val) or val < 0 or (name in ('Periode pembelian','Masa penggunaan maksimum') and (val < 1 or not val.is_integer())):
            raise ValueError(f'MASTER_PARAMETER: nilai {name} tidak valid.')
        params[name] = val
    if set(movement['Tanggal']) != set(usage['Tanggal']):
        warnings.append('Tanggal pada sheet pemakaian dan pergerakan stok tidak sama. Ringkasan dan forecast dapat berbeda periode.')
    common = movement.merge(usage[['Tanggal','Kebutuhan_Aktual_Dummy_L']],on='Tanggal')
    if not ((common['Kebutuhan_L']-common['Kebutuhan_Aktual_Dummy_L']).abs() < 1e-6).all():
        warnings.append('Kebutuhan pada sheet pemakaian berbeda dari pergerakan stok.')
    daily_purchases = purchases.groupby('Tanggal_Pembelian')['Jumlah_Dibeli_L'].sum()
    stock_in = movement.set_index('Tanggal')['Susu_Masuk_L']
    aligned = pd.concat([daily_purchases.rename('beli'),stock_in.rename('masuk')],axis=1).fillna(0)
    if not ((aligned['beli']-aligned['masuk']).abs() < 1e-6).all():
        warnings.append('Jumlah pembelian dan susu masuk tidak cocok pada sebagian tanggal.')
    if not ((movement['Stok_Awal_L']+movement['Susu_Masuk_L']-movement['Susu_Terpenuhi_L']-movement['Susu_Expired_L']-movement['Stok_Akhir_L']).abs() < 1e-6).all():
        warnings.append('Terdapat ketidaksesuaian neraca stok harian.')
    if not ((movement['Kebutuhan_L']-movement['Susu_Terpenuhi_L']-movement['Stockout_L']).abs() < 1e-6).all():
        warnings.append('Kebutuhan, pemenuhan dan stockout tidak seimbang pada sebagian tanggal.')
    if len(movement)>1 and not ((movement['Stok_Awal_L'].iloc[1:].to_numpy()-movement['Stok_Akhir_L'].iloc[:-1].to_numpy()).__abs__()<1e-6).all():
        warnings.append('Stok awal tidak sama dengan stok akhir baris sebelumnya pada sebagian tanggal.')
    if len(usage)>1 and (usage['Tanggal'].diff().dropna().dt.days != 1).any():
        warnings.append('Tanggal pemakaian tidak berurutan; SMA menggunakan tiga catatan terakhir, bukan selalu tiga hari kalender.')
    return movement, usage, purchases, params, warnings

def decision(D,P,S,C,H,budget):
    if not all(math.isfinite(float(v)) and v>=0 for v in (D,P,S,C,H,budget)) or P<1:
        raise ValueError('Parameter keputusan tidak valid.')
    K=D*P; Q=max(0,K-S); X=max(0,C-S); rec=min(Q,X); B=rec*H
    return dict(K=K,Q=Q,X=X,rec=rec,B=B,shortage=max(0,Q-rec),over_budget=B>budget,over_capacity=S>C)

def forecast(usage):
    df=usage[['Tanggal','Kebutuhan_Aktual_Dummy_L']].copy().sort_values('Tanggal')
    df['SMA3']=df['Kebutuhan_Aktual_Dummy_L'].shift(1).rolling(3,min_periods=1).mean()
    df.loc[df['SMA3'].isna(),'SMA3']=25.0
    return df, float(df['Kebutuhan_Aktual_Dummy_L'].tail(3).mean())

def number(v,dec=1):
    return f'{float(v):,.{dec}f}'.replace(',','_').replace('.',',').replace('_','.')

def liters(v): return number(v)+' L'
def rupiah(v): return 'Rp'+number(v,0)
