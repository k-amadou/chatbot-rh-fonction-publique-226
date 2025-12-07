# app/nlp_module.py
from nltk.chat.util import Chat, reflections

pairs = [
    # Politesse
    [r"^(bonjour|salut|coucou|bonsoir)$", ["Bonjour 👋 Comment puis-je vous aider ?"]],
    [r"(merci|thanks)", ["Avec plaisir 😊"]],
    [r"(au revoir|bye)", ["Au revoir 👋"]],
    
    # Congés
    [r"(cong[ée]|absence)", ["Les demandes de congé se font via le portail RH."]],
    [r"(maternit[ée]|grossesse)", ["Le congé maternité est de 14 semaines environ."]],
    [r"(paternit[ée])", ["Le congé paternité nécessite un acte de naissance."]],
    
    # Maladie
    [r"(maladie|certificat)", ["Déposez un certificat médical sous 48h."]],
    
    # Paie
    [r"(paie|salaire)", ["La paie est versée le 25 du mois."]],
    
    # Mutation
    [r"(mutation|affectation)", ["Les mutations se font par demande écrite validée par la DRH."]],
]

_chat = Chat(pairs, reflections)

def get_bot_response(text: str) -> str:
    text = (text or "").lower().strip()
    rep = _chat.respond(text)
    return rep or "Désolé, je n’ai pas compris. Essayez des mots-clés comme : congé, paie, mutation…"
