import streamlit as st
import sqlite3
import pandas as pd
import datetime
import hashlib
import plotly.express as px

# --- 1. VERİTABANI VE KURULUM ---
def init_db():
    conn = sqlite3.connect('klinik_yonetim.db')
    c = conn.cursor()
    
    # Kullanıcılar (Yönetici, Sekreter, Danışman)
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    password TEXT,
                    role TEXT,
                    full_name TEXT,
                    phone TEXT,
                    email TEXT)''')
    
    # Danışanlar
    c.execute('''CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tc_no TEXT,
                    full_name TEXT,
                    dob DATE,
                    gender TEXT,
                    emergency_contact TEXT,
                    therapy_type TEXT,
                    assigned_consultant TEXT)''')
    
    # Randevular ve Finans
    c.execute('''CREATE TABLE IF NOT EXISTS appointments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER,
                    consultant_username TEXT,
                    date DATE,
                    time TIME,
                    fee REAL,
                    discount REAL,
                    payment_method TEXT,
                    consultant_share_percentage REAL,
                    is_consultant_paid BOOLEAN DEFAULT 0,
                    status TEXT,
                    notes TEXT)''')
    
    # Takvim/Müsaitlik (Basit Yapı)
    c.execute('''CREATE TABLE IF NOT EXISTS availability (
                    consultant_username TEXT,
                    day_of_week TEXT,
                    start_time TIME,
                    end_time TIME)''')

    # Varsayılan Yönetici Oluştur (Eğer yoksa)
    c.execute("SELECT * FROM users WHERE username = 'admin'")
    if not c.fetchone():
        # Şifre: admin123 (Hashlenmiş hali)
        default_pass = hashlib.sha256('admin123'.encode()).hexdigest()
        c.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)", 
                  ('admin', default_pass, 'Yönetici', 'Süper Yönetici', '5550000000', 'admin@klinik.com'))
    
    conn.commit()
    conn.close()

def run_query(query, params=(), return_data=False):
    conn = sqlite3.connect('klinik_yonetim.db')
    c = conn.cursor()
    c.execute(query, params)
    if return_data:
        data = c.fetchall()
        conn.close()
        return data
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# --- 2. GİRİŞ PANELİ ---
def login_page():
    st.markdown("<h1 style='text-align: center; color: #2E86C1;'>Klinik Yönetim Sistemi</h1>", unsafe_allow_html=True)
    st.markdown("---")
    
    col1, col2, col3 = st.columns([1,2,1])
    with col2:
        st.subheader("Giriş Yap")
        username = st.text_input("Kullanıcı Adı")
        password = st.text_input("Şifre", type='password')
        
        if st.button("Giriş"):
            hashed_pw = hash_password(password)
            user = run_query("SELECT * FROM users WHERE username = ? AND password = ?", (username, hashed_pw), return_data=True)
            
            if user:
                st.session_state['logged_in'] = True
                st.session_state['username'] = user[0][0]
                st.session_state['role'] = user[0][2]
                st.session_state['full_name'] = user[0][3]
                st.rerun()
            else:
                st.error("Hatalı kullanıcı adı veya şifre.")

# --- 3. SEKRETER PANELİ ---
def secretary_panel():
    st.title(f"Hoşgeldiniz, {st.session_state['full_name']} (Sekreter)")
    
    tab1, tab2, tab3 = st.tabs(["Randevu Oluştur", "Danışan Kayıt", "Takvim Görünümü"])
    
    # Danışmanları Çek
    consultants = run_query("SELECT username, full_name FROM users WHERE role = 'Danışman'", return_data=True)
    consultant_dict = {c[1]: c[0] for c in consultants} if consultants else {}
    
    with tab1:
        st.subheader("Yeni Randevu")
        if not consultant_dict:
            st.warning("Sistemde kayıtlı danışman yok.")
        else:
            selected_consultant_name = st.selectbox("Danışman Seç", list(consultant_dict.keys()))
            selected_consultant_user = consultant_dict[selected_consultant_name]
            
            # Danışana göre filtrele
            clients = run_query("SELECT id, full_name FROM clients", return_data=True) # Sekreter herkesi görür
            client_dict = {c[1]: c[0] for c in clients} if clients else {}
            
            if not client_dict:
                st.warning("Önce danışan kaydı yapmalısınız.")
            else:
                c_name = st.selectbox("Danışan Seç", list(client_dict.keys()))
                c_id = client_dict[c_name]
                
                col_a, col_b = st.columns(2)
                with col_a:
                    r_date = st.date_input("Tarih")
                    r_time = st.time_input("Saat")
                    payment_method = st.selectbox("Ödeme Yöntemi", ["Peşin", "Kredi Kartı", "Havale"])
                
                with col_b:
                    fee = st.number_input("Seans Ücreti (TL)", min_value=0.0, step=100.0)
                    discount = st.number_input("İndirim Oranı (%)", min_value=0.0, max_value=100.0, step=5.0)
                    cons_share = st.number_input("Danışman Payı (%)", value=50.0) # Default %50
                
                if st.button("Randevuyu Kaydet"):
                    run_query("INSERT INTO appointments (client_id, consultant_username, date, time, fee, discount, payment_method, consultant_share_percentage, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                              (c_id, selected_consultant_user, r_date, str(r_time), fee, discount, payment_method, cons_share, "Planlandı"))
                    st.success("Randevu başarıyla oluşturuldu!")

    with tab2:
        st.subheader("Yeni Danışan Kartı")
        tc = st.text_input("TC Kimlik No")
        name = st.text_input("Adı Soyadı")
        dob = st.date_input("Doğum Tarihi", min_value=datetime.date(1940,1,1))
        gender = st.selectbox("Cinsiyet", ["Kadın", "Erkek", "Diğer"])
        emergency = st.text_input("Acil Durumda Aranacak Kişi (İsim - Tel)")
        g_type = st.selectbox("Görüşme Türü", ["Bireysel Yetişkin", "Bireysel Ergen", "Bireysel Çocuk", "Eş Danışmanlığı", "Test Görüşmesi"])
        
        # Danışan kime atanacak? (Opsiyonel)
        assign_cons = st.selectbox("Atanacak Danışman (Opsiyonel)", ["Belirsiz"] + list(consultant_dict.keys()))
        assign_user = consultant_dict[assign_cons] if assign_cons != "Belirsiz" else None
        
        if st.button("Danışanı Kaydet"):
            run_query("INSERT INTO clients (tc_no, full_name, dob, gender, emergency_contact, therapy_type, assigned_consultant) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (tc, name, dob, gender, emergency, g_type, assign_user))
            st.success("Danışan sisteme eklendi.")

    with tab3:
        st.subheader("Randevu Listesi")
        app_data = run_query("""
            SELECT a.date, a.time, c.full_name, u.full_name, a.status 
            FROM appointments a 
            JOIN clients c ON a.client_id = c.id
            JOIN users u ON a.consultant_username = u.username
            ORDER BY a.date DESC
        """, return_data=True)
        if app_data:
            df_app = pd.DataFrame(app_data, columns=["Tarih", "Saat", "Danışan", "Danışman", "Durum"])
            st.dataframe(df_app, use_container_width=True)
        else:
            st.info("Henüz kayıtlı randevu yok.")

# --- 4. DANIŞMAN PANELİ ---
def consultant_panel():
    st.title(f"Panelim: {st.session_state['full_name']}")
    current_user = st.session_state['username']
    
    tab1, tab2, tab3 = st.tabs(["Danışanlarım", "Takvimim & Randevular", "Hakediş & Finans"])
    
    with tab1:
        st.subheader("Danışan Listesi")
        # Sadece kendi danışanlarını gör
        my_clients = run_query("SELECT full_name, therapy_type, emergency_contact FROM clients WHERE assigned_consultant = ?", (current_user,), return_data=True)
        
        # Ayrıca randevu geçmişi olan ama atanmamış danışanları da görebilmeli mi? 
        # Güvenlik gereği sadece "assigned" olanları gösteriyoruz.
        
        if my_clients:
            df_cli = pd.DataFrame(my_clients, columns=["Ad Soyad", "Tür", "Acil Durum"])
            st.dataframe(df_cli)
        else:
            st.info("Size atanmış danışan bulunmamaktadır.")

    with tab2:
        st.subheader("Müsaitlik Ayarla")
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            day = st.selectbox("Gün", ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"])
            s_time = st.time_input("Başlangıç", value=datetime.time(9,0))
            e_time = st.time_input("Bitiş", value=datetime.time(17,0))
            if st.button("Müsaitlik Ekle"):
                run_query("INSERT INTO availability VALUES (?, ?, ?, ?)", (current_user, day, str(s_time), str(e_time)))
                st.success("Takvime işlendi.")
        
        with col_c2:
            st.write("**Randevularım**")
            my_apps = run_query("""
                SELECT a.date, a.time, c.full_name, a.status, a.notes 
                FROM appointments a 
                JOIN clients c ON a.client_id = c.id 
                WHERE a.consultant_username = ? ORDER BY a.date""", (current_user,), return_data=True)
            if my_apps:
                df_my_apps = pd.DataFrame(my_apps, columns=["Tarih", "Saat", "Danışan", "Durum", "Notlar"])
                st.dataframe(df_my_apps)
    
    with tab3:
        st.subheader("Finansal Durum & Teyitleşme")
        # Hakediş Hesaplama: Ücret * (1 - İndirim/100) * (Pay/100)
        # Örnek: 1000 TL, %10 indirim = 900 TL. %50 Pay = 450 TL hakediş.
        
        earnings_query = """
            SELECT a.id, a.date, c.full_name, a.fee, a.discount, a.consultant_share_percentage, a.is_consultant_paid
            FROM appointments a
            JOIN clients c ON a.client_id = c.id
            WHERE a.consultant_username = ?
        """
        earnings = run_query(earnings_query, (current_user,), return_data=True)
        
        if earnings:
            data = []
            total_pending = 0
            for row in earnings:
                app_id, date, client, fee, disc, share_pct, is_paid = row
                real_fee = fee * (1 - disc/100)
                my_share = real_fee * (share_pct/100)
                status = "Ödendi" if is_paid else "Bekliyor"
                if not is_paid:
                    total_pending += my_share
                data.append([app_id, date, client, real_fee, my_share, status])
            
            df_earn = pd.DataFrame(data, columns=["ID", "Tarih", "Danışan", "Tahsilat", "Hakedişim", "Durum"])
            
            st.dataframe(df_earn.style.format({"Tahsilat": "{:.2f}", "Hakedişim": "{:.2f}"}))
            
            st.info(f"Bekleyen Toplam Hakedişiniz: **{total_pending:.2f} TL**")
            
            st.markdown("---")
            st.write("### Hakediş Onayı")
            st.write("Eğer yöneticiden ödemenizi aldıysanız, aşağıdan ilgili seansı seçip onaylayın.")
            
            # Sadece ödenmemişleri listele
            pending_ids = [d[0] for d in data if d[5] == "Bekliyor"]
            if pending_ids:
                conf_id = st.selectbox("Ödemesini aldığınız seans ID'si", pending_ids)
                if st.button("Ödemeyi Aldım (Teyit Et)"):
                    run_query("UPDATE appointments SET is_consultant_paid = 1 WHERE id = ?", (conf_id,))
                    st.success("Teyit edildi! Teşekkürler.")
                    st.rerun()
            else:
                st.write("Onaylanacak bekleyen ödeme yok.")

# --- 5. YÖNETİCİ PANELİ ---
def admin_panel():
    st.title("Yönetici Kontrol Paneli")
    
    tab1, tab2, tab3 = st.tabs(["İstatistikler", "Kullanıcı Yönetimi", "Tüm Kayıtlar"])
    
    with tab1:
        st.subheader("Ofis Performansı")
        
        # Basit İstatistikler
        total_income = run_query("SELECT SUM(fee * (1 - discount/100)) FROM appointments", return_data=True)[0][0] or 0
        total_clients = run_query("SELECT COUNT(*) FROM clients", return_data=True)[0][0]
        total_apps = run_query("SELECT COUNT(*) FROM appointments", return_data=True)[0][0]
        
        kpi1, kpi2, kpi3 = st.columns(3)
        kpi1.metric("Toplam Ciro (Tahmini)", f"{total_income:.2f} TL")
        kpi2.metric("Toplam Danışan", total_clients)
        kpi3.metric("Yapılan Görüşme", total_apps)
        
        st.markdown("---")
        
        # Grafikler
        col_g1, col_g2 = st.columns(2)
        
        with col_g1:
            st.caption("Danışan Türü Dağılımı")
            type_data = run_query("SELECT therapy_type, COUNT(*) FROM clients GROUP BY therapy_type", return_data=True)
            if type_data:
                df_type = pd.DataFrame(type_data, columns=["Tür", "Sayı"])
                fig1 = px.pie(df_type, values='Sayı', names='Tür', hole=0.4)
                st.plotly_chart(fig1, use_container_width=True)
        
        with col_g2:
            st.caption("Danışman Bazlı Görüşme Sayıları")
            cons_perf = run_query("SELECT u.full_name, COUNT(a.id) FROM users u LEFT JOIN appointments a ON u.username = a.consultant_username WHERE u.role='Danışman' GROUP BY u.full_name", return_data=True)
            if cons_perf:
                df_perf = pd.DataFrame(cons_perf, columns=["Danışman", "Görüşme Sayısı"])
                fig2 = px.bar(df_perf, x='Danışman', y='Görüşme Sayısı')
                st.plotly_chart(fig2, use_container_width=True)

    with tab2:
        st.subheader("Kullanıcı Ekle / Yönet")
        
        with st.expander("Yeni Kullanıcı Ekle"):
            new_user = st.text_input("Kullanıcı Adı (Benzersiz)")
            new_pass = st.text_input("Şifre", type='password')
            new_role = st.selectbox("Rol", ["Danışman", "Sekreter", "Yönetici"])
            new_name = st.text_input("Ad Soyad")
            new_phone = st.text_input("Telefon")
            new_email = st.text_input("E-mail")
            
            if st.button("Kullanıcıyı Kaydet"):
                try:
                    hashed = hash_password(new_pass)
                    run_query("INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)", (new_user, hashed, new_role, new_name, new_phone, new_email))
                    st.success(f"{new_name} başarıyla eklendi.")
                except sqlite3.IntegrityError:
                    st.error("Bu kullanıcı adı zaten alınmış.")
        
        st.write("Mevcut Kullanıcılar")
        users = run_query("SELECT username, role, full_name, phone FROM users", return_data=True)
        st.dataframe(pd.DataFrame(users, columns=["Kullanıcı Adı", "Rol", "İsim", "Tel"]))

    with tab3:
        st.write("Tüm randevu ve finansal detaylar burada listelenebilir (Detaylı admin görünümü).")
        all_data = run_query("SELECT * FROM appointments", return_data=True)
        st.dataframe(pd.DataFrame(all_data))

# --- ANA UYGULAMA AKIŞI ---
def main():
    init_db()
    
    if 'logged_in' not in st.session_state:
        st.session_state['logged_in'] = False
        
    if not st.session_state['logged_in']:
        login_page()
    else:
        with st.sidebar:
            st.write(f"Kullanıcı: **{st.session_state['full_name']}**")
            st.write(f"Rol: **{st.session_state['role']}**")
            if st.button("Çıkış Yap"):
                st.session_state['logged_in'] = False
                st.session_state['username'] = None
                st.session_state['role'] = None
                st.rerun()
        
        # Role Göre Yönlendirme
        role = st.session_state['role']
        
        if role == 'Yönetici':
            admin_panel()
        elif role == 'Sekreter':
            secretary_panel()
        elif role == 'Danışman':
            consultant_panel()
        else:
            st.error("Rol tanımlanamadı.")

if __name__ == '__main__':
    main()