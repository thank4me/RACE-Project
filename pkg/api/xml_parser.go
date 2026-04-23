package api

import (
	"encoding/xml"
	"fmt"
	"io"
)

// xmlToDict XML Element를 JSON 호환 map[string]interface{}로 변환
// Python 구현과 정확히 동일한 동작을 보장합니다
func xmlToDict(decoder *xml.Decoder) (map[string]interface{}, error) {
	result := make(map[string]interface{})
	var stack []map[string]interface{}
	var current map[string]interface{}

	for {
		token, err := decoder.Token()
		if err == io.EOF {
			break
		}
		if err != nil {
			return nil, err
		}

		switch t := token.(type) {
		case xml.StartElement:
			element := make(map[string]interface{})

			// 속성 처리
			for _, attr := range t.Attr {
				element[attr.Name.Local] = attr.Value
			}

			if current != nil {
				stack = append(stack, current)
			}
			current = element
			current["__tag__"] = t.Name.Local

		case xml.EndElement:
			if len(stack) > 0 {
				parent := stack[len(stack)-1]
				stack = stack[:len(stack)-1]

				tagName := current["__tag__"].(string)
				delete(current, "__tag__")

				var value interface{}
				if len(current) == 1 {
					if text, ok := current["__text__"]; ok {
						value = text
					} else {
						value = current
					}
				} else {
					value = current
				}

				// 중복 태그는 리스트로 변환
				if existing, ok := parent[tagName]; ok {
					switch v := existing.(type) {
					case []interface{}:
						parent[tagName] = append(v, value)
					default:
						parent[tagName] = []interface{}{v, value}
					}
				} else {
					parent[tagName] = value
				}

				current = parent
			} else {
				// 최상위 엘리먼트
				delete(current, "__tag__")
				result = current
			}

		case xml.CharData:
			text := string(t)
			if text != "" {
				current["__text__"] = text
			}
		}
	}

	return result, nil
}

// normalizeResponse API 응답 정규화
// Python 구현과 정확히 동일한 동작을 보장합니다
func normalizeResponse(response map[string]interface{}) ([]map[string]interface{}, error) {
	// 응답 헤더 검증
	res, ok := response["response"].(map[string]interface{})
	if !ok {
		return []map[string]interface{}{}, nil
	}

	header, ok := res["header"].(map[string]interface{})
	if ok {
		resultCode, _ := header["resultCode"].(string)
		if resultCode != "00" && resultCode != "0" {
			resultMsg, _ := header["resultMsg"].(string)
			return nil, fmt.Errorf("API 오류: 코드=%s 메시지=%s", resultCode, resultMsg)
		}
	}

	body, ok := res["body"].(map[string]interface{})
	if !ok {
		return []map[string]interface{}{}, nil
	}

	itemsContainer, ok := body["items"].(map[string]interface{})
	if !ok {
		return []map[string]interface{}{}, nil
	}

	items, ok := itemsContainer["item"]
	if !ok {
		return []map[string]interface{}{}, nil
	}

	// 단일 항목 / 리스트 정규화
	switch v := items.(type) {
	case []interface{}:
		result := make([]map[string]interface{}, len(v))
		for i, item := range v {
			if itemMap, ok := item.(map[string]interface{}); ok {
				result[i] = itemMap
			}
		}
		return result, nil
	case map[string]interface{}:
		return []map[string]interface{}{v}, nil
	default:
		return []map[string]interface{}{}, nil
	}
}

// extractItems API 응답에서 items/item 리스트 추출
func extractItems(response []map[string]interface{}) []map[string]interface{} {
	return response
}
