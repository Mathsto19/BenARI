import os
import random
from datetime import datetime, timedelta, time
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_bcrypt import Bcrypt
from flask_login import (
    LoginManager, UserMixin, login_user, login_required, logout_user
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY'] = 'chave-ultra-secreta-dev'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///clinica_total.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

basedir = os.path.abspath(os.path.dirname(__file__))
app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'static', 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# ----------------
# MODELOS
# ----------------

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)


class Paciente(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    # Dados Pessoais
    nome = db.Column(db.String(150), nullable=False)
    nome_social = db.Column(db.String(150))
    cpf = db.Column(db.String(14))
    rg = db.Column(db.String(20))
    data_nascimento = db.Column(db.String(10))  # YYYY-MM-DD
    sexo = db.Column(db.String(20))
    estado_civil = db.Column(db.String(20))
    profissao = db.Column(db.String(100))
    nacionalidade = db.Column(db.String(50), default='Brasileira')
    nome_mae = db.Column(db.String(150))
    nome_pai = db.Column(db.String(150))

    # Contato
    telefone = db.Column(db.String(20))
    telefone_secundario = db.Column(db.String(20))
    email = db.Column(db.String(100))

    # Endereço
    cep = db.Column(db.String(10))
    endereco = db.Column(db.String(200))
    numero = db.Column(db.String(20))
    complemento = db.Column(db.String(100))
    bairro = db.Column(db.String(100))
    cidade = db.Column(db.String(100))
    uf = db.Column(db.String(2))

    # Sistema
    status = db.Column(db.String(50), default="Em Tratamento")
    foto_perfil = db.Column(db.String(200), default='default.jpg')
    observacoes = db.Column(db.Text)

    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)


class Agendamento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data_hora = db.Column(db.DateTime, nullable=False)
    duracao = db.Column(db.Integer, default=50)  # minutos
    status = db.Column(db.String(20), default="Agendado")
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    paciente = db.relationship('Paciente', backref='agendamentos')


class Sessao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data = db.Column(db.DateTime, default=datetime.utcnow)
    relatorio = db.Column(db.Text)
    paciente_id = db.Column(db.Integer, db.ForeignKey('paciente.id'), nullable=False)
    paciente = db.relationship('Paciente', backref='sessoes')


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# -----------------------------
# MIGRAÇÃO "DE EMERGÊNCIA" (SQLite)
# -----------------------------
def ensure_db_schema():
    """Se o banco antigo não tiver 'duracao', adiciona."""
    try:
        with db.engine.begin() as conn:
            cols = [row[1] for row in conn.execute(text("PRAGMA table_info(agendamento);")).fetchall()]
            if 'duracao' not in cols:
                conn.execute(text("ALTER TABLE agendamento ADD COLUMN duracao INTEGER DEFAULT 50;"))
                conn.execute(text("UPDATE agendamento SET duracao = 50 WHERE duracao IS NULL;"))
                print("✅ Schema atualizado: coluna 'duracao' adicionada em agendamento.")
    except Exception as e:
        print("⚠️ Não consegui garantir schema automaticamente:", e)


# ----------------
# ROTAS
# ----------------

@app.route('/')
@login_required
def dashboard():
    hora_atual = datetime.now().hour
    if 0 <= hora_atual < 6:
        saudacao = "Boa Madrugada"
    elif 6 <= hora_atual < 12:
        saudacao = "Bom Dia"
    elif 12 <= hora_atual < 18:
        saudacao = "Boa Tarde"
    else:
        saudacao = "Boa Noite"

    apelidos = ["meu amor", "vencedora", "raio de sol", "minha vida", "doutora linda", "orgulho", "inspiração"]
    mensagem_carinhosa = f"{saudacao}, {random.choice(apelidos).title()}!"

    pacientes = Paciente.query.order_by(Paciente.data_criacao.desc()).all()
    agendamentos = Agendamento.query.order_by(Agendamento.data_hora).all()

    return render_template(
        'dashboard.html',
        pacientes=pacientes,
        agendamentos=agendamentos,
        mensagem=mensagem_carinhosa
    )


@app.route('/criar_paciente', methods=['GET', 'POST'])
@login_required
def criar_paciente():
    if request.method == 'POST':
        novo = Paciente(
            nome=request.form.get('nome'),
            cpf=request.form.get('cpf'),
            rg=request.form.get('rg'),
            data_nascimento=request.form.get('data_nascimento'),
            sexo=request.form.get('sexo'),
            estado_civil=request.form.get('estado_civil'),
            nome_mae=request.form.get('nome_mae'),
            email=request.form.get('email'),
            telefone=request.form.get('telefone'),
            cep=request.form.get('cep'),
            endereco=request.form.get('endereco'),
            numero=request.form.get('numero'),
            complemento=request.form.get('complemento'),
            bairro=request.form.get('bairro'),
            cidade=request.form.get('cidade'),
            uf=request.form.get('uf'),
            observacoes=request.form.get('observacoes'),
            status="Em Tratamento"
        )

        db.session.add(novo)
        db.session.commit()

        if 'foto' in request.files:
            file = request.files['foto']
            if file and file.filename != '':
                filename = secure_filename(f"paciente_{novo.id}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                novo.foto_perfil = filename
                db.session.commit()

        flash('Paciente cadastrado com sucesso!', 'success')
        return redirect(url_for('ver_paciente', id=novo.id))

    p_vazio = Paciente(nome="", cpf="", endereco="", observacoes="")
    return render_template('perfil_paciente.html', p=p_vazio, novo=True)


# Alias: o modal do dashboard posta em /novo_paciente
@app.route('/novo_paciente', methods=['POST'])
@login_required
def novo_paciente():
    nome = request.form.get('nome')
    if not nome:
        flash('Erro: informe o nome do paciente.', 'danger')
        return redirect(url_for('dashboard'))

    novo = Paciente(
        nome=nome,
        telefone=request.form.get('telefone'),
        data_nascimento=request.form.get('data_nascimento'),
        status="Em Tratamento"
    )
    db.session.add(novo)
    db.session.commit()

    flash('Paciente criado!', 'success')
    return redirect(url_for('dashboard'))


@app.route('/paciente/<int:id>', methods=['GET', 'POST'])
@login_required
def ver_paciente(id):
    paciente = Paciente.query.get_or_404(id)

    if request.method == 'POST':
        paciente.nome = request.form.get('nome')
        paciente.cpf = request.form.get('cpf')
        paciente.rg = request.form.get('rg')
        paciente.data_nascimento = request.form.get('data_nascimento')
        paciente.sexo = request.form.get('sexo')
        paciente.estado_civil = request.form.get('estado_civil')
        paciente.nome_mae = request.form.get('nome_mae')
        paciente.email = request.form.get('email')
        paciente.telefone = request.form.get('telefone')
        paciente.cep = request.form.get('cep')
        paciente.endereco = request.form.get('endereco')
        paciente.numero = request.form.get('numero')
        paciente.complemento = request.form.get('complemento')
        paciente.bairro = request.form.get('bairro')
        paciente.cidade = request.form.get('cidade')
        paciente.uf = request.form.get('uf')
        paciente.observacoes = request.form.get('observacoes')

        if 'foto' in request.files:
            file = request.files['foto']
            if file and file.filename != '':
                filename = secure_filename(f"paciente_{paciente.id}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                paciente.foto_perfil = filename

        db.session.commit()
        flash('Dados atualizados com sucesso!', 'success')
        return redirect(url_for('ver_paciente', id=id))

    return render_template('perfil_paciente.html', p=paciente, novo=False)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username')).first()
        if user and bcrypt.check_password_hash(user.password, request.form.get('password')):
            login_user(user)
            return redirect(url_for('dashboard'))

        flash('Usuário ou senha inválidos.', 'danger')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


# -----------------------------
# API: listagem de agendamentos
# -----------------------------
@app.route('/api/agendamentos')
@login_required
def api_agendamentos():
    agendamentos = Agendamento.query.all()
    eventos = []

    cores = {
        'Agendado': '#0d6efd',       # azul
        'Em andamento': '#fd7e14',   # laranja (auto)
        'Encerrado': '#6c757d',      # cinza (auto)
        'Finalizado': '#198754',     # verde
        'Cancelado': '#dc3545',      # vermelho
        # Compatibilidade (caso existam registros antigos):
        'Confirmado': '#198754',
        'Realizado': '#198754',
    }

    agora = datetime.now()

    def _foto_url(fn: str) -> str:
        fn = (fn or '').strip().replace('\\\\', '/').replace('\\', '/')
        if (not fn) or (fn.lower() == 'default.jpg'):
            return ''
        if fn.startswith('static/'):
            fn = fn[len('static/'):]
        rel = fn[fn.index('uploads/'):] if 'uploads/' in fn else f'uploads/{fn}'
        return url_for('static', filename=rel)

    for a in agendamentos:
        inicio = a.data_hora
        fim = a.data_hora + timedelta(minutes=(a.duracao or 50))

        status_db = (a.status or 'Agendado').strip()

        # Compatibilidade: versões antigas usavam "Confirmado" / "Realizado"
        if status_db in ('Confirmado', 'Realizado'):
            status_db = 'Finalizado'

        status_display = status_db

        # Status automático (apenas visual)
        if status_db not in ('Cancelado', 'Finalizado'):
            if agora >= fim:
                status_display = 'Encerrado'
            elif inicio <= agora < fim:
                status_display = 'Em andamento'

        cor = cores.get(status_display, '#0d6efd')

        eventos.append({
            'id': a.id,
            'title': a.paciente.nome,
            'start': inicio.isoformat(),
            'end': fim.isoformat(),
            'backgroundColor': cor,
            'borderColor': cor,
            'extendedProps': {
                'status': status_db,
                'status_display': status_display,
                'paciente_id': a.paciente_id,
                'duracao': a.duracao or 50,
                'paciente_foto_url': _foto_url(a.paciente.foto_perfil)
            }
        })

    return jsonify(eventos)


# -----------------------------
# POST: criar agendamento
# -----------------------------
@app.route('/novo_agendamento', methods=['POST'])
@login_required
def novo_agendamento():
    # 1. Dados Básicos
    pid = request.form.get('paciente_id')
    duracao = int(request.form.get('duracao', 50))
    tipo_agendamento = request.form.get('tipo_agendamento', 'unico') # 'unico' ou 'grade'
    
    if not pid:
        flash('Erro: Selecione um paciente.', 'danger')
        return redirect(url_for('dashboard'))

    paciente_id_int = int(pid)
    total_criados = 0

    try:
        # --- CENÁRIO 1: Agendamento Único (Simples) ---
        if tipo_agendamento == 'unico':
            data_str = request.form.get('data_hora_unica')
            if not data_str:
                flash('Erro: Data não informada.', 'danger')
                return redirect(url_for('dashboard'))
            
            dt = datetime.strptime(data_str, '%Y-%m-%dT%H:%M')
            novo = Agendamento(
                paciente_id=paciente_id_int,
                data_hora=dt,
                duracao=duracao,
                status="Agendado"
            )
            db.session.add(novo)
            total_criados = 1

        # --- CENÁRIO 2: Grade Recorrente (Profissional) ---
        else:
            data_inicio_str = request.form.get('data_inicio_ciclo') 
            
            # NOVOS CAMPOS: Quantidade e Unidade
            qtd_repeticao = int(request.form.get('qtd_repeticao', 1))
            unidade = request.form.get('unidade_repeticao', 'semanas') # 'semanas' ou 'meses'
            
            if not data_inicio_str:
                flash('Erro: Defina a data de início do ciclo.', 'danger')
                return redirect(url_for('dashboard'))

            dt_inicio = datetime.strptime(data_inicio_str, '%Y-%m-%d')
            
            # Lógica de conversão para dias totais (Limite de segurança: ~6 meses)
            dias_totais = 0
            
            if unidade == 'meses':
                # Trava de segurança: Máximo 6 meses
                if qtd_repeticao > 6: 
                    qtd_repeticao = 6
                    flash('Nota: Limitado a 6 meses por vez por segurança.', 'info')
                dias_totais = qtd_repeticao * 30  # Aproximação comercial de 30 dias
                
            else: # semanas
                # Trava de segurança: Máximo 24 semanas
                if qtd_repeticao > 24: 
                    qtd_repeticao = 24
                    flash('Nota: Limitado a 24 semanas por vez.', 'info')
                dias_totais = qtd_repeticao * 7
            
            # Percorre dia a dia a partir do inicio
            for i in range(dias_totais):
                dia_atual = dt_inicio + timedelta(days=i)
                weekday = dia_atual.weekday() # 0=Segunda, ..., 5=Sábado, 6=Domingo
                
                # Verifica se este dia da semana foi marcado
                if request.form.get(f'check_dia_{weekday}'):
                    hora_str = request.form.get(f'hora_dia_{weekday}')
                    
                    if hora_str:
                        data_hora_final_str = f"{dia_atual.strftime('%Y-%m-%d')}T{hora_str}"
                        dt_final = datetime.strptime(data_hora_final_str, '%Y-%m-%dT%H:%M')
                        
                        novo = Agendamento(
                            paciente_id=paciente_id_int,
                            data_hora=dt_final,
                            duracao=duracao,
                            status="Agendado"
                        )
                        db.session.add(novo)
                        total_criados += 1

        db.session.commit()
        
        if total_criados > 0:
            flash(f'{total_criados} sessões agendadas com sucesso!', 'success')
        else:
            flash('Nenhuma sessão criada. Verifique os dias selecionados.', 'warning')

    except Exception as e:
        db.session.rollback()
        print(f"ERRO: {e}")
        flash('Erro interno ao processar agendamento.', 'danger')

    return redirect(url_for('dashboard'))

# -----------------------------
# Ações do agendamento (status / remarcar)
# -----------------------------
def _parse_datetime_local(value: str) -> datetime:
    if not value:
        raise ValueError("data_hora vazia")
    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M')
    except ValueError:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%S')


@app.route('/api/agendamentos/<int:ag_id>/status', methods=['POST'])
@login_required
def api_agendamento_status(ag_id: int):
    a = Agendamento.query.get_or_404(ag_id)
    payload = request.get_json(silent=True) or request.form

    status = (payload.get('status') or '').strip()

    # Compatibilidade: versões antigas usavam "Confirmado" / "Realizado"
    if status in ('Confirmado', 'Realizado'):
        status = 'Finalizado'

    # Status permitidos no BANCO
    # (os estados "Em andamento" / "Encerrado" são automáticos, só na UI)
    allowed = {'Agendado', 'Finalizado', 'Cancelado'}
    if status not in allowed:
        return jsonify({
            'ok': False,
            'error': f"Status inválido. Use: {', '.join(sorted(allowed))}."
        }), 400

    a.status = status
    db.session.commit()
    return jsonify({'ok': True})


@app.route('/api/agendamentos/<int:ag_id>/remarcar', methods=['POST'])
@login_required
def api_agendamento_remarcar(ag_id: int):
    a = Agendamento.query.get_or_404(ag_id)
    payload = request.get_json(silent=True) or request.form

    data_str = (payload.get('data_hora') or payload.get('start') or '').strip()
    duracao_str = str(payload.get('duracao') or payload.get('duracao_min') or '').strip()

    try:
        nova_data = _parse_datetime_local(data_str)
    except Exception as e:
        return jsonify({'ok': False, 'error': f"Data inválida: {e}"}), 400

    a.data_hora = nova_data

    if duracao_str:
        try:
            a.duracao = max(5, int(duracao_str))
        except ValueError:
            return jsonify({'ok': False, 'error': "Duração inválida"}), 400

    if a.status not in ('Cancelado', 'Finalizado', 'Realizado', 'Confirmado'):
        a.status = 'Agendado'

    db.session.commit()
    return jsonify({'ok': True})


@app.route('/api/agendamentos/<int:ag_id>/apagar', methods=['POST'])
@login_required
def api_agendamento_apagar(ag_id: int):
    """Apaga o agendamento do banco (irreversível)."""
    a = Agendamento.query.get_or_404(ag_id)
    db.session.delete(a)
    db.session.commit()
    return jsonify({'ok': True})


# =========================
# API: Gerenciar agenda (em massa)
# =========================

def _parse_hhmm(value: str):
    value = (value or '').strip()
    if not value:
        raise ValueError("Horário vazio.")
    parts = value.split(':')
    if len(parts) != 2:
        raise ValueError("Horário deve estar no formato HH:MM.")
    hh = int(parts[0])
    mm = int(parts[1])
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError("Horário fora do intervalo.")
    return hh, mm


@app.route('/api/pacientes', methods=['GET'])
@login_required
def api_listar_pacientes():
    # Lista pacientes (com busca simples por nome)
    q = (request.args.get('q') or '').strip()
    query = Paciente.query

    if q:
        like = f"%{q}%"
        try:
            query = query.filter(Paciente.nome.ilike(like))
        except Exception:
            query = query.filter(Paciente.nome.like(like))

    def _foto_url(fn: str) -> str:
        fn = (fn or '').strip().replace('\\\\', '/').replace('\\', '/')
        if (not fn) or (fn.lower() == 'default.jpg'):
            return ''
        if fn.startswith('static/'):
            fn = fn[len('static/'):]
        rel = fn[fn.index('uploads/'):] if 'uploads/' in fn else f'uploads/{fn}'
        return url_for('static', filename=rel)

    pacientes = query.order_by(Paciente.nome.asc()).limit(50).all()
    return jsonify([
        {'id': p.id, 'nome': p.nome, 'telefone': p.telefone or '', 'foto_url': _foto_url(p.foto_perfil)}
        for p in pacientes
    ])



@app.route('/api/pacientes/<int:paciente_id>/agenda_futura', methods=['GET'])
@login_required
def api_agenda_futura_paciente(paciente_id: int):
    # Retorna sessões futuras do paciente para gerenciamento em massa
    p = Paciente.query.get_or_404(paciente_id)
    now = datetime.now()

    def _foto_url(fn: str) -> str:
        fn = (fn or '').strip().replace('\\\\', '/').replace('\\', '/')
        if (not fn) or (fn.lower() == 'default.jpg'):
            return ''
        if fn.startswith('static/'):
            fn = fn[len('static/'):]
        rel = fn[fn.index('uploads/'):] if 'uploads/' in fn else f'uploads/{fn}'
        return url_for('static', filename=rel)

    ags = (Agendamento.query
           .filter(Agendamento.paciente_id == paciente_id)
           .filter(Agendamento.data_hora >= now - timedelta(minutes=1))
           .order_by(Agendamento.data_hora.asc())
           .all())

    return jsonify({
        'paciente': {'id': p.id, 'nome': p.nome, 'telefone': p.telefone or '', 'foto_url': _foto_url(p.foto_perfil)},
        'agendamentos': [
            {
                'id': a.id,
                'data_hora': a.data_hora.isoformat(),
                'duracao': a.duracao,
                'status': a.status
            }
            for a in ags
        ]
    })



@app.route('/api/agendamentos/bulk', methods=['POST'])
@login_required
def api_agendamentos_bulk():
    # Ações em massa:
    # - cancel: marca como Cancelado
    # - delete: apaga do banco
    # - reschedule_time: troca só o horário (mantém a data)
    # - reschedule_weekly: reorganiza como 1x por semana (dia da semana + horário),
    #   a partir da primeira sessão selecionada (sempre movendo para frente).

    payload = request.get_json(silent=True) or {}
    action = (payload.get('action') or '').strip()
    ids = payload.get('ids') or []

    if not isinstance(ids, list) or not ids:
        return jsonify({'ok': False, 'error': "Informe 'ids' (lista) com pelo menos 1 agendamento."}), 400

    # Normaliza ids (int) e evita duplicados
    try:
        ids = sorted({int(x) for x in ids})
    except Exception:
        return jsonify({'ok': False, 'error': "IDs inválidos."}), 400

    ags = Agendamento.query.filter(Agendamento.id.in_(ids)).all()
    if not ags:
        return jsonify({'ok': False, 'error': "Nenhum agendamento encontrado para os IDs informados."}), 404

    if action == 'cancel':
        for a in ags:
            if a.status != 'Finalizado':
                a.status = 'Cancelado'
        db.session.commit()
        return jsonify({'ok': True, 'updated': len(ags)})

    if action == 'delete':
        for a in ags:
            db.session.delete(a)
        db.session.commit()
        return jsonify({'ok': True, 'deleted': len(ags)})

    if action == 'reschedule_time':
        try:
            hh, mm = _parse_hhmm(payload.get('time') or '')
        except Exception as e:
            return jsonify({'ok': False, 'error': str(e)}), 400

        for a in ags:
            a.data_hora = a.data_hora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if a.status not in ('Cancelado', 'Finalizado'):
                a.status = 'Agendado'
        db.session.commit()
        return jsonify({'ok': True, 'updated': len(ags)})

    if action == 'reschedule_weekly':
        try:
            weekday = int(payload.get('weekday'))
        except Exception:
            return jsonify({'ok': False, 'error': "weekday inválido (0=Seg ... 6=Dom)."}), 400
        if weekday < 0 or weekday > 6:
            return jsonify({'ok': False, 'error': "weekday fora do intervalo (0..6)."}), 400

        try:
            hh, mm = _parse_hhmm(payload.get('time') or '')
        except Exception as e:
            return jsonify({'ok': False, 'error': str(e)}), 400

        ags_sorted = sorted(ags, key=lambda x: x.data_hora)

        base_dt = ags_sorted[0].data_hora
        base_date = base_dt.date()

        # Move sempre "para frente" até alcançar o weekday desejado.
        days_ahead = (weekday - base_dt.weekday()) % 7
        first_date = base_date + timedelta(days=days_ahead)
        first_dt = datetime.combine(first_date, time(hh, mm))

        for i, a in enumerate(ags_sorted):
            a.data_hora = first_dt + timedelta(days=7 * i)
            if a.status not in ('Cancelado', 'Finalizado'):
                a.status = 'Agendado'

        db.session.commit()
        return jsonify({'ok': True, 'updated': len(ags_sorted)})

    return jsonify({
        'ok': False,
        'error': "Ação inválida. Use: cancel, delete, reschedule_time, reschedule_weekly."
    }), 400


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        ensure_db_schema()

        if not User.query.filter_by(username='admin').first():
            pw = bcrypt.generate_password_hash('admin').decode('utf-8')
            db.session.add(User(username='admin', password=pw))
            db.session.commit()

    app.run(debug=True)
