# ============================================================
# model.py — ResNet50 + GraphSAGE GNN Ensemble
# ============================================================

import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import models
from torch_geometric.nn import SAGEConv, global_mean_pool
from torch_geometric.data import Data


class ModelConfig:
    KNN_K       = 5
    GNN_HIDDEN  = 512
    NUM_CLASSES = 2
    FEAT_DIM    = 2048   # ResNet50 output

cfg = ModelConfig()


class CNNBackbone(nn.Module):
    def __init__(self):
        super().__init__()
        base          = models.resnet50(weights=None)
        self.features = nn.Sequential(*list(base.children())[:-2])
        self.pool     = nn.AdaptiveAvgPool2d((1, 1))
        self.feat_dim = 2048

    def forward(self, x):
        return self.pool(self.features(x)).flatten(1)


def build_knn_graph(features: torch.Tensor, k: int) -> Data:
    n    = features.size(0)
    norm = F.normalize(features, p=2, dim=1)
    sim  = torch.mm(norm, norm.t())
    sim.fill_diagonal_(-float("inf"))
    k    = min(k, n - 1)
    _, topk = sim.topk(k, dim=1)
    row  = torch.arange(n, device=features.device).unsqueeze(1).expand(-1, k).reshape(-1)
    col  = topk.reshape(-1)
    edge_index = torch.stack([torch.cat([row, col]), torch.cat([col, row])], dim=0)
    return Data(x=features, edge_index=edge_index)


class GNNClassifier(nn.Module):
    def __init__(self, in_dim: int):
        super().__init__()
        self.conv1 = SAGEConv(in_dim,         cfg.GNN_HIDDEN)
        self.conv2 = SAGEConv(cfg.GNN_HIDDEN, cfg.GNN_HIDDEN)
        self.bn1   = nn.BatchNorm1d(cfg.GNN_HIDDEN)
        self.bn2   = nn.BatchNorm1d(cfg.GNN_HIDDEN)
        self.drop  = nn.Dropout(0.3)
        self.fc    = nn.Linear(cfg.GNN_HIDDEN, cfg.NUM_CLASSES)

    def forward(self, data):
        x, ei, b = data.x, data.edge_index, data.batch
        x = F.relu(self.bn1(self.conv1(x, ei))); x = self.drop(x)
        x = F.relu(self.bn2(self.conv2(x, ei))); x = self.drop(x)
        return self.fc(global_mean_pool(x, b))


class DeepfakeEnsemble(nn.Module):
    def __init__(self):
        super().__init__()
        self.cnn      = CNNBackbone()
        self.gnn      = GNNClassifier(cfg.FEAT_DIM)
        self.cnn_head = nn.Sequential(
            nn.Linear(cfg.FEAT_DIM, 256), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(256, cfg.NUM_CLASSES),
        )
        self.alpha = nn.Parameter(torch.tensor(0.5))

    def forward(self, x):
        B     = x.size(0)
        feats = self.cnn(x)
        if B < 2:
            return self.cnn_head(feats)
        g       = build_knn_graph(feats.detach(), cfg.KNN_K)
        g.batch = torch.zeros(B, dtype=torch.long, device=x.device)
        g       = g.to(x.device)
        alpha   = torch.sigmoid(self.alpha)
        return alpha * self.gnn(g) + (1 - alpha) * self.cnn_head(feats)


def load_model(model_path: str, device: torch.device) -> DeepfakeEnsemble:
    model      = DeepfakeEnsemble().to(device)
    ckpt       = torch.load(model_path, map_location=device, weights_only=False)
    state_dict = ckpt.get("model_state_dict", ckpt)
    model.load_state_dict(state_dict)
    model.eval()
    return model
