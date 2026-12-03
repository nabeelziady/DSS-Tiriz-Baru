"""TIRIZ DSS — run: python -m streamlit run app3.py"""
import base64
import hashlib
from html import escape
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from tiriz_core import load_workbook_data, decision, forecast, liters, rupiah, number

st.set_page_config(page_title='TIRIZ | Decision Support System', page_icon='🥛', layout='wide', initial_sidebar_state='expanded')
ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT / 'Database_ModelBase_SPK_Tiriz_Revisi_Dosen_v3.xlsx'
GREEN='#087F58'; NAVY='#17365D'; AMBER='#C58826'; RED='#C14343'; MUTED='#657E72'

st.markdown('<style>'+ (ROOT/'style.css').read_text(encoding='utf-8') +'</style>',unsafe_allow_html=True)

def header():
    logo = ROOT/'logo_tiriz.png'
    mark = '<div class="logo wordmark">TIRIZ</div>'
    if logo.is_file():
        encoded=base64.b64encode(logo.read_bytes()).decode('ascii')
        mark=f'<img class="logo" alt="Logo Tiriz FTIP Unpad" src="data:image/png;base64,{encoded}">'
    st.markdown(f'''<div class="hero">{mark}<div><div class="eyebrow">TIRIZ / INVENTORY INTELLIGENCE</div><h1>Decision Support System</h1><div class="sub">Penentuan jumlah pembelian susu · Predictive Analytics<br>FTIP — Universitas Padjadjaran</div></div><div class="hero-side">KELOMPOK 4<br>SPK / 2026</div></div>''',unsafe_allow_html=True)

def section(kicker,title,desc=None):
    st.markdown(f'<div class="section-kicker">{escape(kicker)}</div>',unsafe_allow_html=True)
    st.subheader(title)
    if desc: st.caption(desc)

def chart_style(fig, y='Liter', height=325):
    fig.update_layout(template='plotly_white',paper_bgcolor='#FFFFFF',plot_bgcolor='#FFFFFF',font=dict(color='#34564A',size=12),height=height,margin=dict(l=12,r=16,t=15,b=15),legend=dict(orientation='h',y=1.02,x=0,yanchor='bottom'),hovermode='x unified',yaxis_title=y,xaxis_title=None,separators=',.')
    fig.update_xaxes(showgrid=False,tickformat='%d %b')
    fig.update_yaxes(gridcolor='#E8EFEB',rangemode='tozero',zeroline=False)
    return fig

def draw(fig,key):
    st.plotly_chart(fig,use_container_width=True,theme=None,config={'displaylogo':False},key=key)

def date_text(d): return pd.Timestamp(d).strftime('%d/%m/%Y')

def history_table(df,date_col,key,name):
    view=df.copy()
    view[date_col]=view[date_col].dt.strftime('%d-%m-%Y')
    st.dataframe(view,use_container_width=True,hide_index=True)
    st.download_button('Unduh CSV',view.to_csv(index=False).encode('utf-8-sig'),file_name=name,mime='text/csv',key=key)

with st.sidebar:
    st.markdown('## TIRIZ / DSS')
    st.caption('Manajemen persediaan bahan baku susu')
    st.divider()
    st.markdown('**Sumber database**')
    uploaded=st.file_uploader('Unggah file Excel database',type=['xlsx'],help='Gunakan workbook dengan struktur sheet dan kolom yang sama.')
    st.caption('File unggahan berlaku untuk sesi pengguna ini, bukan pembaruan database publik.')
    st.divider()
    st.markdown('**Tentang model**')
    st.caption('SMA3 · Perencanaan kebutuhan · Batas kapasitas · Peringatan anggaran')
    st.caption('Prototipe akademik — Kelompok 4')

header()
# Store parsed data only within the current user's session. BytesIO lives in core.
try:
    if uploaded is not None:
        raw=uploaded.getvalue(); source_name=uploaded.name
    elif DEFAULT.is_file():
        raw=DEFAULT.read_bytes(); source_name=DEFAULT.name
    else:
        st.info('Unggah database Excel melalui sidebar atau letakkan file bawaan satu folder dengan app3.py.')
        st.stop()
    digest=hashlib.sha256(raw).hexdigest()
    if st.session_state.get('active_digest') != digest:
        parsed=load_workbook_data(raw)
        st.session_state['parsed_data']=parsed
        st.session_state['active_digest']=digest
        # Reset old inputs when database changes, even if an earlier file is reopened.
        for k in ['D','P','S','C','H','budget']:
            st.session_state.pop('sim_'+k,None)
    movement,usage,purchases,params,warnings=st.session_state['parsed_data']
except Exception as e:
    st.error(f'Gagal membaca file Excel: {e}')
    st.info('Periksa sheet PERGERAKAN_STOK, TRANSAKSI_PEMAKAIAN, TRANSAKSI_PEMBELIAN, MASTER_PARAMETER. Hapus unggahan untuk kembali ke file bawaan.')
    st.stop()

start=usage['Tanggal'].min(); end=usage['Tanggal'].max()
fc,next_demand=forecast(usage)
last_stock=float(movement['Stok_Akhir_L'].iloc[-1])
last_price=float(purchases['Harga_per_L_Rp'].iloc[-1])
period=int(params['Periode pembelian']); shelf=int(params['Masa penggunaan maksimum'])
capacity=float(params['Kapasitas penyimpanan']); owner_budget=float(params['Batas anggaran pembelian'])
st.markdown(f'''<div class="source-strip"><span class="sim-label">DATA SIMULASI</span><strong>{date_text(start)} — {date_text(end)}</strong><span>{len(usage)} catatan kebutuhan harian</span><span>·</span><span>{escape(source_name)}</span></div>''',unsafe_allow_html=True)
st.caption('Data historis proyek adalah dummy, bukan transaksi aktual Tiriz. Kapasitas penyimpanan dan anggaran merupakan parameter asumsi yang dapat diubah.')
if warnings:
    with st.expander(f'Perhatian: {len(warnings)} catatan validasi data',expanded=True):
        for w in warnings: st.warning(w)
        st.caption('Data dibaca sesuai isi Excel; sistem tidak mengisi sheet yang tertinggal secara otomatis. Periksa sebelum memakai rekomendasi.')

tabs=st.tabs(['Ringkasan','Simulasi keputusan','Analisis & forecast','Riwayat data','Panduan model'])

# Simulation is evaluated first, so its results also appear on the overview tab.
with tabs[1]:
    section('02 / Decision lab','Simulasi keputusan pembelian','Ubah nilai parameter untuk melihat rekomendasi dan biaya secara langsung.')
    defaults={'D':round(next_demand,2),'P':period,'S':last_stock,'C':capacity,'H':int(round(last_price)),'budget':int(round(owner_budget))}
    def set_scenario(values):
        for k,v in values.items(): st.session_state['sim_'+k]=v
    def sample(): set_scenario({'D':25.0,'P':2,'S':15.0,'C':70.0,'H':13000,'budget':1000000})
    a,b=st.columns(2)
    a.button('Gunakan data terbaru',on_click=set_scenario,args=(defaults,),use_container_width=True)
    b.button('Contoh simulasi 35 L',on_click=sample,use_container_width=True)
    inputs,result=st.columns([3,2],gap='medium')
    with inputs:
        with st.container(border=True):
            st.markdown('**Parameter keputusan**')
            l,r=st.columns(2)
            with l:
                D=st.number_input('D · Kebutuhan harian (L/hari)',min_value=0.0,value=defaults['D'],step=0.5,key='sim_D',help='Nilai awal: rata-rata tiga catatan kebutuhan terakhir.')
                S=st.number_input('S · Stok layak pakai (L)',min_value=0.0,value=defaults['S'],step=1.0,key='sim_S',help='Periksa umur dan kualitas susu sebelum menggunakan stok akhir sebagai stok layak.')
                H=st.number_input('H · Harga susu (Rp/L)',min_value=0,value=defaults['H'],step=500,key='sim_H')
            with r:
                P=st.number_input('P · Periode pembelian (hari)',min_value=1,value=defaults['P'],step=1,key='sim_P')
                C=st.number_input('C · Kapasitas penyimpanan (L)',min_value=0.0,value=defaults['C'],step=1.0,key='sim_C')
                budget=st.number_input('Batas anggaran owner (Rp)',min_value=0,value=defaults['budget'],step=50000,key='sim_budget')
            st.caption('Nilai awal harga berasal dari pembelian terakhir. Stok awal simulasi adalah stok akhir terbaru, belum validasi fisik.')
    d=decision(D,P,S,C,H,budget)
    with result:
        st.markdown(f'''<div class="result-panel"><div class="label">Rekomendasi pembelian</div><div class="value">{liters(d['rec'])}</div><div class="cost">{rupiah(d['B'])}</div><div class="note">Estimasi biaya per siklus · keputusan akhir oleh pengelola</div></div>''',unsafe_allow_html=True)
        if d['over_capacity']:
            st.error('Stok awal melebihi kapasitas. Periksa input dan kondisi penyimpanan.')
        elif d['Q']>d['X']:
            st.warning(f"Kapasitas membatasi pembelian. Kebutuhan belum terpenuhi: {liters(d['shortage'])}.")
        elif d['rec']==0:
            st.info('Tidak perlu membeli menurut model dasar.')
        else:
            st.success('Rekomendasi memenuhi kebutuhan model dan batas kapasitas.')
        if d['over_budget']: st.warning('Estimasi biaya melebihi anggaran. Jumlah beli tidak otomatis dikurangi.')
        else: st.caption('Estimasi biaya berada dalam batas anggaran yang dimasukkan.')
    if P!=period: st.warning(f'Periode simulasi berbeda dari jadwal pembelian pada master data ({period} hari).')
    if P>shelf: st.warning(f'Periode melebihi masa penggunaan susu ({shelf} hari); model tidak menjamin kecukupan stok layak sepanjang siklus.')
    if S>D and P>1: st.caption('Stok layak yang tidak dapat digunakan sebelum batas masa pakai harus dikeluarkan dari S. Model tidak memeriksa batch secara otomatis.')
    c=st.columns(3)
    for col,label,val in zip(c,['K · Kebutuhan siklus','Q · Kebutuhan beli','X · Sisa kapasitas'],[d['K'],d['Q'],d['X']]): col.metric(label,liters(val))
    with st.container(border=True):
        st.markdown('**Kebutuhan dan cakupan persediaan**')
        stock_used=min(S,d['K']); buy_used=min(d['rec'],max(0,d['K']-stock_used)); gap=max(0,d['K']-stock_used-buy_used)
        fig=go.Figure()
        for label,value,color in [('Stok layak',stock_used,NAVY),('Rekomendasi beli',buy_used,GREEN),('Belum terpenuhi',gap,RED)]:
            fig.add_bar(y=['Cakupan kebutuhan'],x=[value],name=label,orientation='h',marker_color=color,hovertemplate='%{x:.2f} L<extra>%{fullData.name}</extra>')
        fig.update_layout(template='plotly_white',barmode='stack',height=155,margin=dict(l=10,r=10,t=35,b=25),legend=dict(orientation='h',y=1.22,x=0),xaxis_title='Liter',yaxis=dict(showticklabels=False),paper_bgcolor='white',plot_bgcolor='white',font_color=NAVY)
        draw(fig,'coverage')


with tabs[0]:
    section('01 / Overview','Ringkasan operasional','Seluruh periode data historis yang dimuat.')
    c=st.columns(4)
    c[0].metric('Total kebutuhan',liters(usage['Kebutuhan_Aktual_Dummy_L'].sum()))
    c[1].metric('Total pembelian',liters(purchases['Jumlah_Dibeli_L'].sum()))
    c[2].metric('Hari stockout',f"{int((movement['Stockout_L']>0).sum())} hari",help=f"{liters(movement['Stockout_L'].sum())} kebutuhan tidak terpenuhi")
    c[3].metric('Susu kedaluwarsa',liters(movement['Susu_Expired_L'].sum()),help=f"{int((movement['Susu_Expired_L']>0).sum())} hari terjadi kedaluwarsa")
    left,right=st.columns([3,2],gap='medium')
    with left:
        with st.container(border=True):
            st.markdown('**Kebutuhan & stok akhir**')
            fig=go.Figure()
            for col,label,color in [('Kebutuhan_L','Kebutuhan',NAVY),('Stok_Akhir_L','Stok akhir',GREEN)]:
                fig.add_scatter(x=movement['Tanggal'],y=movement[col],name=label,mode='lines+markers',line=dict(color=color,width=2.3),marker=dict(size=4))
            draw(chart_style(fig),'overview_trend')
    with right:
        st.markdown(f'''<div class="result-panel"><div class="label">Hasil simulasi aktif</div><div class="value">{liters(d['rec'])}</div><div class="cost">{rupiah(d['B'])}</div><div class="note">Ubah nilai pada tab Simulasi keputusan.</div></div>''',unsafe_allow_html=True)
        if d['over_capacity'] or d['Q']>d['X'] or d['over_budget'] or P>shelf: st.warning('Ada parameter atau batas operasional yang perlu ditinjau pada tab Simulasi keputusan.')
        st.metric('Forecast kebutuhan berikutnya (SMA3)',liters(next_demand)+'/hari')
    c=st.columns(3)
    c[0].metric('Pemakaian terpenuhi',liters(movement['Susu_Terpenuhi_L'].sum()))
    c[1].metric('Kebutuhan tidak terpenuhi',liters(movement['Stockout_L'].sum()))
    c[2].metric('Total biaya pembelian',rupiah(purchases['Total_Biaya_Rp'].sum()))
    st.caption('Kebutuhan berbeda dari pemakaian terpenuhi jika terjadi stockout. Nilai forecast berasal dari tiga catatan kebutuhan terakhir, bukan pembacaan sel formula Excel.')

with tabs[2]:
    section('03 / Analytics','Analisis persediaan & forecast','Grafik interaktif menggunakan data dari workbook aktif.')
    range_choice=st.radio('Rentang grafik',['Seluruh periode','30 hari terakhir','14 hari terakhir'],horizontal=True)
    n={'30 hari terakhir':30,'14 hari terakhir':14}.get(range_choice)
    last=max(movement['Tanggal'].max(),usage['Tanggal'].max())
    cutoff=last-pd.Timedelta(days=n-1) if n else min(movement['Tanggal'].min(),usage['Tanggal'].min())
    mv=movement[movement['Tanggal']>=cutoff]; fv=fc[fc['Tanggal']>=cutoff]
    a,b=st.columns(2,gap='medium')
    with a:
        with st.container(border=True):
            st.markdown('**Kebutuhan dan stok akhir harian**')
            fig=go.Figure()
            for col,label,color in [('Kebutuhan_L','Kebutuhan',NAVY),('Stok_Akhir_L','Stok akhir',GREEN)]: fig.add_scatter(x=mv['Tanggal'],y=mv[col],name=label,mode='lines+markers',line_color=color,marker_size=4)
            draw(chart_style(fig),'analytics_stock')
    with b:
        with st.container(border=True):
            st.markdown('**Pembelian masuk dan susu kedaluwarsa**')
            fig=go.Figure()
            for col,label,color in [('Susu_Masuk_L','Susu masuk',GREEN),('Susu_Expired_L','Kedaluwarsa',AMBER)]: fig.add_bar(x=mv['Tanggal'],y=mv[col],name=label,marker_color=color)
            fig.update_layout(barmode='group'); draw(chart_style(fig),'analytics_purchase')
    a,b=st.columns(2,gap='medium')
    with a:
        with st.container(border=True):
            st.markdown('**Forecast kebutuhan — SMA3**')
            fig=go.Figure()
            fig.add_scatter(x=fv['Tanggal'],y=fv['Kebutuhan_Aktual_Dummy_L'],name='Kebutuhan historis',mode='lines+markers',line_color=NAVY,marker_size=4)
            fig.add_scatter(x=fv['Tanggal'],y=fv['SMA3'],name='SMA3',mode='lines',line=dict(color=GREEN,dash='dash',width=2.4))
            fig.add_scatter(x=[end+pd.Timedelta(days=1)],y=[next_demand],name='Prediksi berikutnya',mode='markers',marker=dict(color=AMBER,size=11,symbol='diamond'))
            draw(chart_style(fig,'L/hari'),'analytics_forecast')
            st.caption('SMA3 memakai data sebelum tanggal yang diprediksi. Catatan awal memakai asumsi 25 L/hari.')
    with b:
        with st.container(border=True):
            st.markdown('**Risiko stockout dan pemborosan**')
            fig=go.Figure()
            fig.add_bar(x=mv['Tanggal'],y=mv['Stockout_L'],name='Stockout',marker_color=RED)
            fig.add_bar(x=mv['Tanggal'],y=mv['Susu_Expired_L'],name='Kedaluwarsa',marker_color=AMBER)
            fig.update_layout(barmode='group'); draw(chart_style(fig),'analytics_risk')
    with st.container(border=True):
        st.markdown('**Sensitivitas biaya terhadap harga**')
        st.caption(f"Jumlah pembelian tetap {liters(d['rec'])}, menggunakan skenario harga Rp12.000–15.000/L.")
        prices=[12000,13000,14000,15000]; costs=[p*d['rec'] for p in prices]
        fig=go.Figure(go.Bar(x=[rupiah(p)+'/L' for p in prices],y=costs,marker_color=[GREEN]*4,text=[rupiah(v) for v in costs],textposition='auto'))
        fig.update_layout(template='plotly_white',height=280,margin=dict(l=15,r=15,t=15,b=15),paper_bgcolor='white',plot_bgcolor='white',font_color=NAVY,yaxis_title='Biaya (Rp)'); fig.update_yaxes(rangemode='tozero',gridcolor='#E8EFEB'); draw(fig,'prices')

with tabs[3]:
    section('04 / Data explorer','Riwayat operasional','Periksa transaksi sumber dan unduh data dalam format CSV.')
    sub=st.tabs(['Pergerakan stok','Pembelian','Pemakaian','Forecast SMA3'])
    for tab,df,col,key,name in zip(sub,[movement,purchases,usage,fc],['Tanggal','Tanggal_Pembelian','Tanggal','Tanggal'],['csv_stock','csv_buy','csv_use','csv_fc'],['pergerakan_stok_tiriz.csv','transaksi_pembelian_tiriz.csv','transaksi_pemakaian_tiriz.csv','forecast_tiriz.csv']):
        with tab:
            st.caption(f'{len(df)} catatan')
            history_table(df,col,key,name)

with tabs[4]:
    section('05 / Documentation','Panduan sistem','DSS membantu pengelola mengambil keputusan, bukan menggantikan keputusan manusia.')
    st.markdown('**DBMS → MBMS → DGMS → Pengelola Tiriz**')
    st.write('DBMS: workbook Excel sebagai sumber data. MBMS: SMA3 dan perhitungan rekomendasi dengan pembatas kapasitas. DGMS: antarmuka dashboard untuk input, visualisasi, dan peringatan.')
    st.markdown('**Parameter model**')
    st.dataframe(pd.DataFrame([('D','Perkiraan kebutuhan','L/hari'),('P','Periode pembelian','hari/siklus'),('S','Stok layak pakai','L'),('C','Kapasitas penyimpanan','L'),('H','Harga susu','Rp/L'),('K','Kebutuhan siklus','L/siklus'),('Q','Kebutuhan pembelian dasar','L/siklus'),('X','Sisa kapasitas','L'),('Q rekomendasi','Rekomendasi pembelian','L/siklus'),('B','Estimasi biaya','Rp/siklus')],columns=['Simbol','Definisi','Satuan']),hide_index=True,use_container_width=True)
    with st.expander('Lihat rumus Model Base'):
        for formula in [r'K=D\times P',r'Q=\max(0,K-S)',r'X=\max(0,C-S)',r'Q_{rekomendasi}=\min(Q,X)',r'B=Q_{rekomendasi}\times H']: st.latex(formula)
        st.caption('Harga memengaruhi biaya, bukan jumlah liter rekomendasi. Batas anggaran berfungsi sebagai peringatan.')
    st.info('Gunakan file .xlsx dengan empat sheet sumber yang sama. Baris boleh ditambah. Data batch, stok, dan transaksi perlu diperbarui secara konsisten; hasil forecast dan simulasi dihitung ulang di Python.')
    st.caption('Tidak ada login admin, penyimpanan unggahan permanen, atau pengubahan workbook otomatis. Jangan unggah data rahasia ke aplikasi publik. Validasi umur, kualitas susu, kapasitas aktual, dan harga terbaru sebelum pembelian.')
st.divider()
st.caption('TIRIZ DSS • Kelompok 4 • Teknologi Industri Pertanian — Universitas Padjadjaran • Prototipe akademik')
