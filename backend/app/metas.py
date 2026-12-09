"""Meta mensal de leads do grupo (hoje 4.500/mês, contando o total do Meta: formulário + site +
WhatsApp — o mesmo número do card "Leads Gerados" com todas as marcas).

É uma meta só, do grupo inteiro: não existe meta por marca nem de vendas. Fica gravada na linha
única de `sistema_estado` e é editada em Configurações (só admin).
"""

from sqlalchemy.orm import Session

from app.models import SistemaEstado

META_LEADS_PADRAO = 4500


def _estado(db: Session) -> SistemaEstado:
    estado = db.query(SistemaEstado).first()
    if not estado:
        estado = SistemaEstado()
        db.add(estado)
        db.flush()
    return estado


def meta_leads_mes(db: Session) -> int:
    estado = db.query(SistemaEstado).first()
    if estado and estado.meta_leads_mes is not None:
        return estado.meta_leads_mes
    return META_LEADS_PADRAO


def definir_meta_leads_mes(db: Session, valor: int) -> int:
    estado = _estado(db)
    estado.meta_leads_mes = valor
    db.commit()
    return valor
