# 部署架构文档

## 1. 部署环境概述

篮球俱乐部管理系统支持多种部署环境，从本地开发到生产环境，提供完整的部署解决方案。

## 2. 部署架构图

```
┌─────────────────────────────────────────────────────────────┐
│                       生产环境                                │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                    Kubernetes集群                    │    │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌───────┐  │    │
│  │  │   Web   │  │  API    │  │  Worker │  │ Redis │  │    │
│  │  │  Pod    │  │  Pod    │  │  Pod    │  │  Pod  │  │    │
│  │  └─────────┘  └─────────┘  └─────────┘  └───────┘  │    │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐             │    │
│  │  │PostgreSQL│  │ MinIO   │  │监控系统 │             │    │
│  │  │ Stateful │  │ Pod     │  │ Pod     │             │    │
│  │  │   Set    │  └─────────┘  └─────────┘             │    │
│  │  └─────────┘                                        │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       测试环境                                │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                 Docker Compose集群                   │    │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌───────┐  │    │
│  │  │ Django  │  │  Vue    │  │ Celery  │  │ Redis │  │    │
│  │  │容器     │  │ 容器    │  │ Worker  │  │容器   │  │    │
│  │  └─────────┘  └─────────┘  └─────────┘  └───────┘  │    │
│  │  ┌─────────┐  ┌─────────┐                          │    │
│  │  │PostgreSQL│  │ MinIO   │                          │    │
│  │  │容器      │  │容器     │                          │    │
│  │  └─────────┘  └─────────┘                          │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       开发环境                                │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                   本地开发环境                        │    │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐              │    │
│  │  │ Django  │  │  Vue    │  │ SQLite  │              │    │
│  │  │开发服务器│  │开发服务器│  │数据库   │              │    │
│  │  └─────────┘  └─────────┘  └─────────┘              │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

## 3. 开发环境部署

### 3.1 环境要求
- **操作系统**: Windows 10/11, macOS, Linux
- **Python**: 3.8+
- **Node.js**: 16.0+
- **Git**: 2.0+

### 3.2 本地开发设置

#### 后端设置
```bash
# 1. 克隆项目
git clone <repository-url>
cd basketball-club-system

# 2. 创建虚拟环境
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 数据库迁移
python manage.py migrate

# 5. 创建超级用户
python manage.py createsuperuser

# 6. 运行开发服务器
python manage.py runserver
```

#### 前端设置
```bash
# 1. 进入前端目录
cd frontend

# 2. 安装依赖
npm install

# 3. 运行开发服务器
npm run serve
```

### 3.3 Docker开发环境
```yaml
# docker-compose.dev.yml
version: '3.8'

services:
  db:
    image: postgres:14
    environment:
      POSTGRES_DB: basketball_club
      POSTGRES_USER: admin
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  minio:
    image: minio/minio
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    ports:
      - "9000:9000"
      - "9001:9001"
    volumes:
      - minio_data:/data

  backend:
    build:
      context: .
      dockerfile: Dockerfile.backend
    environment:
      DATABASE_URL: postgresql://admin:password@db:5432/basketball_club
      REDIS_URL: redis://redis:6379/0
      MINIO_ENDPOINT: minio:9000
    ports:
      - "8000:8000"
    depends_on:
      - db
      - redis
      - minio
    volumes:
      - .:/app
      - media_volume:/app/media

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile.frontend
    ports:
      - "8080:8080"
    volumes:
      - ./frontend:/app
      - /app/node_modules

volumes:
  postgres_data:
  minio_data:
  media_volume:
```

## 4. 测试环境部署

### 4.1 自动化测试环境
```yaml
# docker-compose.test.yml
version: '3.8'

services:
  test-db:
    image: postgres:14
    environment:
      POSTGRES_DB: test_basketball_club
      POSTGRES_USER: test
      POSTGRES_PASSWORD: test

  test-redis:
    image: redis:7-alpine

  test-backend:
    build:
      context: .
      dockerfile: Dockerfile.backend
    environment:
      DATABASE_URL: postgresql://test:test@test-db:5432/test_basketball_club
      REDIS_URL: redis://test-redis:6379/0
      DJANGO_SETTINGS_MODULE: backend.settings_test
    depends_on:
      - test-db
      - test-redis
    command: >
      sh -c "python manage.py migrate &&
             python manage.py test --parallel"

  test-frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile.frontend
    command: npm run test:unit
```

### 4.2 持续集成配置
```yaml
# .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    
    services:
      postgres:
        image: postgres:14
        env:
          POSTGRES_PASSWORD: postgres
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
        ports:
          - 5432:5432
      
      redis:
        image: redis:7-alpine
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
        ports:
          - 6379:6379

    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.10'
    
    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
    
    - name: Run backend tests
      env:
        DATABASE_URL: postgresql://postgres:postgres@localhost:5432/postgres
        REDIS_URL: redis://localhost:6379/0
      run: |
        python manage.py test --parallel
    
    - name: Set up Node.js
      uses: actions/setup-node@v3
      with:
        node-version: '18'
    
    - name: Install frontend dependencies
      run: |
        cd frontend
        npm ci
    
    - name: Run frontend tests
      run: |
        cd frontend
        npm run test:unit
```

## 5. 生产环境部署

### 5.1 Kubernetes部署配置

#### 命名空间配置
```yaml
# k8s/namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: basketball-club
  labels:
    name: basketball-club
```

#### 配置映射
```yaml
# k8s/configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: basketball-club-config
  namespace: basketball-club
data:
  DJANGO_SETTINGS_MODULE: "backend.settings_production"
  DATABASE_URL: "postgresql://${DB_USER}:${DB_PASSWORD}@postgres-service:5432/${DB_NAME}"
  REDIS_URL: "redis://redis-service:6379/0"
  MINIO_ENDPOINT: "minio-service:9000"
  ALLOWED_HOSTS: "*.example.com,localhost"
  CORS_ALLOWED_ORIGINS: "https://frontend.example.com"
```

#### 密钥配置
```yaml
# k8s/secret.yaml
apiVersion: v1
kind: Secret
metadata:
  name: basketball-club-secrets
  namespace: basketball-club
type: Opaque
data:
  django-secret-key: <base64-encoded-secret>
  db-password: <base64-encoded-password>
  minio-access-key: <base64-encoded-access-key>
  minio-secret-key: <base64-encoded-secret-key>
```

#### 后端部署
```yaml
# k8s/backend-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend-deployment
  namespace: basketball-club
  labels:
    app: backend
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backend
  template:
    metadata:
      labels:
        app: backend
    spec:
      containers:
      - name: backend
        image: basketball-club/backend:latest
        ports:
        - containerPort: 8000
        envFrom:
        - configMapRef:
            name: basketball-club-config
        - secretRef:
            name: basketball-club-secrets
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /health/
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health/
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: backend-service
  namespace: basketball-club
spec:
  selector:
    app: backend
  ports:
  - port: 8000
    targetPort: 8000
  type: ClusterIP
```

#### 前端部署
```yaml
# k8s/frontend-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend-deployment
  namespace: basketball-club
  labels:
    app: frontend
spec:
  replicas: 2
  selector:
    matchLabels:
      app: frontend
  template:
    metadata:
      labels:
        app: frontend
    spec:
      containers:
      - name: frontend
        image: basketball-club/frontend:latest
        ports:
        - containerPort: 80
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
          limits:
            memory: "256Mi"
            cpu: "200m"
---
apiVersion: v1
kind: Service
metadata:
  name: frontend-service
  namespace: basketball-club
spec:
  selector:
    app: frontend
  ports:
  - port: 80
    targetPort: 80
  type: ClusterIP
```

#### Ingress配置
```yaml
# k8s/ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: basketball-club-ingress
  namespace: basketball-club
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
spec:
  tls:
  - hosts:
    - api.example.com
    - app.example.com
    secretName: basketball-club-tls
  rules:
  - host: api.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: backend-service
            port:
              number: 8000
  - host: app.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: frontend-service
            port:
              number: 80
```

### 5.2 数据库部署

#### PostgreSQL StatefulSet
```yaml
# k8s/postgres-statefulset.yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: postgres
  namespace: basketball-club
spec:
  serviceName: postgres
  replicas: 1
  selector:
    matchLabels:
      app: postgres
  template:
    metadata:
      labels:
        app: postgres
    spec:
      containers:
      - name: postgres
        image: postgres:14
        env:
        - name: POSTGRES_DB
          valueFrom:
            configMapKeyRef:
              name: basketball-club-config
              key: DB_NAME
        - name: POSTGRES_USER
          valueFrom:
            configMapKeyRef:
              name: basketball-club-config
              key: DB_USER
        - name: POSTGRES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: basketball-club-secrets
              key: db-password
        ports:
        - containerPort: 5432
        volumeMounts:
        - name: postgres-data
          mountPath: /var/lib/postgresql/data
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "1"
  volumeClaimTemplates:
  - metadata:
      name: postgres-data
    spec:
      accessModes: [ "ReadWriteOnce" ]
      resources:
        requests:
          storage: 20Gi
```

### 5.3 存储部署

#### MinIO部署
```yaml
# k8s/minio-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: minio
  namespace: basketball-club
spec:
  selector:
    matchLabels:
      app: minio
  template:
    metadata:
      labels:
        app: minio
    spec:
      containers:
      - name: minio
        image: minio/minio
        args:
        - server
        - /data
        - --console-address
        - ":9001"
        env:
        - name: MINIO_ROOT_USER
          valueFrom:
            secretKeyRef:
              name: basketball-club-secrets
              key: minio-access-key
        - name: MINIO_ROOT_PASSWORD
          valueFrom:
            secretKeyRef:
              name: basketball-club-secrets
              key: minio-secret-key
        ports:
        - containerPort: 9000
          name: minio
        - containerPort: 9001
          name: console
        volumeMounts:
        - name: storage
          mountPath: /data
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
      volumes:
      - name: storage
        persistentVolumeClaim:
          claimName: minio-pvc
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: minio-pvc
  namespace: basketball-club
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Gi
```

##