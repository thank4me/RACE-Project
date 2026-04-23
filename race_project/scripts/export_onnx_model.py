"""
LightGBM 모델 → ONNX 자동 변환 스크립트
Phase 2.1 구현
"""
import os
import json
import numpy as np
import lightgbm as lgb
import onnxmltools
from onnxmltools.convert.common.data_types import FloatTensorType


def export_lightgbm_to_onnx(model_path: str, output_path: str, metadata_path: str = None):
    """
    LightGBM 모델을 ONNX 포맷으로 변환하고 메타데이터를 임베딩합니다.
    
    Args:
        model_path: LightGBM .txt 모델 파일 경로
        output_path: 출력 ONNX 모델 경로
        metadata_path: 피처 메타데이터 JSON 경로
    """
    print(f"[LOAD] LightGBM model: {model_path}")
    
    # 모델 로딩
    bst = lgb.Booster(model_file=model_path)
    
    # 피처 정보 추출
    feature_names = bst.feature_name()
    n_features = len(feature_names)
    
    print(f"[OK] Model loaded: {n_features} features")
    
    # ONNX 변환
    initial_types = [('float_input', FloatTensorType([None, n_features]))]
    onnx_model = onnxmltools.convert_lightgbm(bst, initial_types=initial_types)
    
    # 메타데이터 추가
    if metadata_path and os.path.exists(metadata_path):
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
            
            # 메타데이터를 ONNX 모델 도메인 필드에 임베딩
            onnx_model.doc_string = json.dumps(metadata, ensure_ascii=False)
    
    # 모델 저장
    with open(output_path, "wb") as f:
        f.write(onnx_model.SerializeToString())
    
    print(f"[OK] ONNX model saved: {output_path}")
    print(f"[OK] Model size: {os.path.getsize(output_path) / 1024 / 1024:.2f} MB")
    
    # 검증
    try:
        import onnxruntime as ort
        session = ort.InferenceSession(output_path)
        print(f"[OK] ONNX runtime validation passed")
        print(f"[OK] Input tensor: {session.get_inputs()[0].name}")
        print(f"[OK] Output tensor: {session.get_outputs()[0].name}")
    except Exception as e:
        print(f"[WARN] ONNX runtime validation failed: {e}")
    
    return True


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("사용법: python export_onnx_model.py [model.txt] [output.onnx] [metadata.json]")
        sys.exit(1)
    
    model_path = sys.argv[1]
    output_path = sys.argv[2]
    metadata_path = sys.argv[3] if len(sys.argv) > 3 else None
    
    export_lightgbm_to_onnx(model_path, output_path, metadata_path)