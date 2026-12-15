// Keep inactive controls in the form so switching servers preserves settings.
window.LEDMatrixWidgets.register('showtime-server', {
  render(container, config, value, context) {
    const form = container.closest('form');
    const picker = form.querySelector('select[name="media_provider"]');
    const original = form.querySelector('input[name="plex_url"]');
    const input = original.cloneNode(false);
    input.value = value;
    container.append(input);
    const hints = {
      plex: 'Plex supports Now Playing, Recently Added, Recently Played and Library. Enter your server URL and Plex token.',
      tofa: 'Use a direct URL and read-only Tofa key. Now Playing takes priority. Choose what appears when idle. Recently Played uses the connected profile.',
      silo: 'For Now Playing use admin:sessions:summary:read. For artwork and library use catalog:read. History needs watch:read. Add a profile key or a profile ID with a scoped account key.'
    };
    const hint = document.createElement('p');
    hint.className = 'mt-2 text-sm text-gray-600';
    picker.after(hint);
    const filters = {
      plex: 'Plex usernames or IDs',
      tofa: 'Tofa usernames, profiles or IDs',
      silo: 'Silo account IDs'
    };
    const users = form.querySelector('[data-setting-key="now_playing_users"]');
    const note = hint.cloneNode(false);
    users.append(note);
    function refresh() {
      const server = picker.value || 'plex';
      hint.textContent = hints[server];
      note.textContent = filters[server] + '. Separate entries with commas. Leave blank for all users.';
      for (const group of form.querySelectorAll('[data-setting-key]')) {
        const key = group.dataset.settingKey;
        const owner = /^(plex|tofa|silo)_/.exec(key);
        const plexOnly = /^(show_recently_|show_library|filter_music|recently_|suppress_recent_|resolve_recent_|prefer_series_|show_summary)/.test(key);
        const visible = owner ? owner[1] === server :
          !plexOnly || server === 'plex';
        group.hidden = !visible;
        if (!visible) group.style.setProperty('display', 'none', 'important');
        else group.style.removeProperty('display');
      }
    }
    picker.addEventListener('change', refresh);
    refresh();
  }
});
