import type { PlayUpdate } from '../services/appUpdate';

/**
 * Asks the player of the Play app whether to update when Play has a newer version: a small card
 * over the game, "Update" opens Play's update screen, "Later" closes it until the next start.
 */
export function offerUpdate(doc: Document, update: PlayUpdate): HTMLElement {
  doc.querySelector('#update-offer')?.remove();
  const card = doc.createElement('aside');
  card.id = 'update-offer';
  card.className = 'update-offer';
  card.setAttribute('role', 'dialog');
  card.setAttribute('aria-label', 'Update Punland');
  const text = doc.createElement('p');
  text.textContent = 'A new version of the game is out. Want to update?';
  const yes = doc.createElement('button');
  yes.type = 'button';
  yes.textContent = 'Update';
  const later = doc.createElement('button');
  later.type = 'button';
  later.className = 'later';
  later.textContent = 'Later';
  yes.addEventListener('click', () => {
    card.remove();
    void update.install();
  });
  later.addEventListener('click', () => card.remove());
  card.append(text, yes, later);
  doc.body.append(card);
  return card;
}
