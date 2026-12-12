<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <action id="org.kloja.Store.gerenciar">
    <description>Manage applications with KLoja</description>
    <description xml:lang="pt_BR">Gerenciar aplicativos pela KLoja</description>
    <message>Authentication is required to install, update or remove applications</message>
    <message xml:lang="pt_BR">Digite sua senha para instalar, atualizar ou remover aplicativos</message>
    <icon_name>org.kloja.Store</icon_name>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>auth_admin</allow_inactive>
      <allow_active>auth_admin_keep</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/usr/libexec/kloja-helper</annotate>
  </action>
</policyconfig>
