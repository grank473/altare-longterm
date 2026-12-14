FROM debian:13-slim
RUN apt-get update -qq && apt-get install -y -qq curl python3 ca-certificates procps sqlite3 && rm -rf /var/lib/apt/lists/*
WORKDIR /root/stack
RUN curl -sL -o /tmp/sb.tar.gz https://github.com/SagerNet/sing-box/releases/download/v1.14.9/sing-box-1.14.9-linux-amd64.tar.gz \
 && tar xzf /tmp/sb.tar.gz -C /tmp && cp /tmp/sing-box-1.14.9-linux-amd64/sing-box . && chmod +x sing-box \
 && curl -sL -o /tmp/xui.tar.gz https://github.com/MHSanaei/3x-ui/releases/download/v3.12.0/x-ui-linux-amd64.tar.gz \
 && tar xzf /tmp/xui.tar.gz && rm /tmp/sb.tar.gz /tmp/xui.tar.gz
COPY stack/ /root/stack/
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
EXPOSE 8080
ENTRYPOINT ["/entrypoint.sh"]
