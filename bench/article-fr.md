# ICT Challenger 2026 : comment j'ai construit QuiZZ

> J'ai participé à l'ICT Challenger 2026 avec **QuiZZ**, un quiz en ligne où la vitesse de réponse fait la différence. Pas de podium, mais un **certificat de participation** et une belle expérience. Voici mon retour d'expérience.

![QuiZZ, le quiz où chaque seconde compte](/api/uploads/2026/11/d104b5a1-cover.png)

🔗 **Voir le projet :** [six.ict-challenger-2026.ch](https://six.ict-challenger-2026.ch)

---

## L'ICT Challenger, c'est quoi ?

![Photo de l'événement ICT Challenger 2026](/api/uploads/2026/11/46e078da-ict-challenger.png)

L'ICT Challenger est une compétition suisse destinée aux jeunes talents de l'informatique. Le principe : recevoir un cahier des charges, puis concevoir et livrer une application complète et fonctionnelle en **deux jours** - exactement comme dans un vrai projet professionnel.

Cette édition 2026 s'est jouée sur **deux jours**. Ce qui rend l'événement intéressant, ce n'est pas seulement le code : on est jugé sur le produit fini, l'expérience utilisateur, la qualité technique et la capacité à présenter son travail.

## Le défi : un quiz… mais pas n'importe lequel

Mon projet s'appelle **QuiZZ**, avec une promesse simple : *« le quiz où chaque seconde compte »*.

Les règles du jeu :

| Élément | Règle |
|---|---|
| Questions par partie | **10** |
| Temps par question | **15 secondes** |
| Réponse entre 0 et 5 s | **3 points** |
| Réponse entre 5 et 10 s | **2 points** |
| Réponse entre 10 et 15 s | **1 point** |
| Mauvaise réponse ou temps écoulé | **0 point** |
| 3 bonnes réponses d'affilée | **+1 point bonus** |

![Page des règles de QuiZZ](/api/uploads/2026/11/b3297a84-regles.png)

L'idée : récompenser non seulement la connaissance, mais aussi les réflexes. Savoir la réponse, c'est bien ; la donner vite, c'est mieux.

## Les fonctionnalités que j'ai développées

### 🎯 Mode solo

![Question d'essai jouable sans compte](/api/uploads/2026/11/0a8febca-question-essai.png)

On joue pour battre son propre record. Une question d'essai est même jouable directement depuis la page d'accueil, **sans créer de compte** — je voulais que n'importe qui puisse tester en un clic.

### ⚔️ Multijoueur en temps réel

![Classement multijoueur en temps réel](/api/uploads/2026/11/07f567a9-multijoueur.png)

On crée une salle et on la partage avec ses amis. La partie démarre automatiquement après **30 secondes**, ou dès que deux joueurs cliquent sur *Démarrer*. Chacun avance à son rythme, et le **classement s'affiche quand tout le monde a terminé**.

### 📚 « En savoir + »

![Explication « En savoir + » générée par IA](/api/uploads/2026/11/b477b17d-en-savoir-plus.png)

Mon ajout préféré. Après chaque erreur, un bouton affiche une **explication générée par IA** (via l'API d'Exoscale), en quelques phrases claires, comme le ferait un prof. Par exemple : *Canberra a été choisie en 1908 comme compromis entre Sydney et Melbourne, qui se disputaient le titre de capitale.* Un quiz qui fait apprendre plutôt que juste sanctionner.

### 👤 Comptes utilisateurs
Création de compte en quelques secondes, connexion, historique des scores, plus les pages indispensables : règles, aide, confidentialité, mentions légales et conditions d'utilisation.

## Côté technique

![Page d'accueil de QuiZZ](/api/uploads/2026/11/021e258d-accueil.png)