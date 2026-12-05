"""RAG 领域异常。

路由层只把这些异常翻译成 HTTP 状态码，不把 Chroma/模型的原生异常直接暴露给用户。
"""


class KnowledgeError(Exception):
    """RAG 相关错误的基类。"""


class KnowledgeSourceMissingError(KnowledgeError):
    """知识库目录不存在。"""


class KnowledgeReadError(KnowledgeError):
    """某个知识文档读取失败。"""


class KnowledgeEmptyError(KnowledgeError):
    """知识库目录存在，但没有可入库的切块。"""


class KnowledgeIndexMissingError(KnowledgeError):
    """向量索引不存在或为空。"""


class KnowledgeIndexMismatchError(KnowledgeError):
    """索引的嵌入模型/维度与当前配置不一致。"""


class EmbeddingConfigError(KnowledgeError):
    """嵌入配置不受支持。"""


class EmbeddingError(KnowledgeError):
    """模型加载或向量化失败。"""
