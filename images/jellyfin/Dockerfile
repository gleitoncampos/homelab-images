FROM jellyfin/jellyfin:12.4@sha256:fea863d0cd9ec445985d9c75fc6ed64e38a1d2766cf0c250a33d553f4fc1b771
# O upstream roda como root e não troca de usuário. Com USER, /config e /cache precisam pertencer a
# 1000:1000; a aceleração por VA-API exige group_add do gid de /dev/dri/renderD128 no compose.
USER 1000:1000
