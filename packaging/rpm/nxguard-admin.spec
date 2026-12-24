Name:		nxguard-admin
Version:	%{?_version}%{!?_version:1.0.8}
Release:	%{?_release}%{!?_release:1}%{?dist}
Summary:	nxguard admin console

License:	Apache-2.0
Source0:	%{name}-%{version}.tar.gz    

%if 0%{?rhel} == 9
BuildRequires:	python3.12-pip
Requires:	python3.12
%else
BuildRequires:	python3-pip
%endif
#Requires:	nxguard-engine>=1.31.8

%undefine __brp_mangle_shebangs
%global debug_package %{nil}

%description
nxguard admin console and API.

%build
# No compilation required for python

%install
install -d %{buildroot}/opt/nxguard/admin
cp -r %{_builddir}/admin/* %{buildroot}/opt/nxguard/admin/

install -d %{buildroot}/opt/nxguard/site-packages
cp -r %{_builddir}/site-packages/* %{buildroot}/opt/nxguard/site-packages

install -d %{buildroot}/opt/nxguard/luajit/share/lua/5.1/nxguard
cp -r %{_builddir}/luajit/* %{buildroot}/opt/nxguard/luajit/share/lua/5.1/nxguard

%pre
getent group nxguard-proxy >/dev/null || groupadd -r nxguard-proxy
getent group nxguard-admin >/dev/null || groupadd -r nxguard-admin
getent passwd nxguard-admin >/dev/null || useradd -r -g nxguard-admin -G nxguard-proxy -d /opt/nxguard -s /bin/false nxguard-admin

%files
%attr(0750, nxguard-admin, nxguard-admin) /opt/nxguard/admin
%attr(0755, nxguard-admin, nxguard-admin) /opt/nxguard/site-packages
%attr(0755, nxguard-admin, nxguard-proxy) /opt/nxguard/luajit/share/lua/5.1/nxguard

%changelog
* Thu Nov 19 2026 Gustavo Liberatti <gustavo@liberatti.com.br> - 1.0.8-1
- Update build dependencies and packaging configuration

* Thu Aug 06 2026 Gustavo Liberatti <gustavo@liberatti.com.br> - 1.0.7-1
- Update build dependencies and packaging configuration

* Wed Feb 11 2026 Gustavo Liberatti <gustavo@liberatti.com.br> - 1.0.7-1
- Fix python dependencies installation and packaging
- Split Core Rule Set into its own package
