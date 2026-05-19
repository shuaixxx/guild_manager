import os, json, glob

saves_dir = r'E:\guild_manager\帮会管理数据\saves'
print('exists:', os.path.exists(saves_dir))

files = os.listdir(saves_dir)
save_files = [f for f in files if f.startswith('存档_') and f.endswith('.json')]
save_files.sort(key=lambda x: os.path.getmtime(os.path.join(saves_dir, x)), reverse=True)
print('save files count:', len(save_files))
print('newest:', save_files[0] if save_files else 'none')

if save_files:
    path = os.path.join(saves_dir, save_files[0])
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    cc = data.get('column_config', {})
    print('column_config keys:', list(cc.keys()))
    print('all_columns:', cc.get('all_columns', [])[:5], '...')
    print('hidden_columns:', cc.get('hidden_columns', []))
