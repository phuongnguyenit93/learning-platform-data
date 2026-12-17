# Lưu đầu vào, phiên bản quy tắc hoặc mô hình, đề xuất, quyết định phê duyệt và chứng từ ERP để truy vết từng lần xử lý

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vì sao mỗi lần chạy workflow ERP cần một hồ sơ truy vết riêng, liên kết được dữ liệu đầu vào, phiên bản logic xử lý, kết quả đề xuất, quyết định của con người và chứng từ được tạo.
2. Phân biệt workflow definition, workflow run, business transaction, rule/model version, approval event và ERP document.
3. Thiết kế định danh và cấu trúc dữ liệu để truy ngược từ một chứng từ ERP về lần xử lý đã tạo ra nó.
4. Lưu đầu vào theo snapshot hoặc tham chiếu phiên bản có thể tái dựng; quản lý thay đổi dữ liệu trong lúc workflow đang chạy.
5. Ghi nhận phiên bản quy tắc, mô hình, prompt/template, schema, dữ liệu tham chiếu và tham số thực thi phù hợp với từng loại workflow.
6. Phân biệt đề xuất tự động với quyết định phê duyệt có thẩm quyền; bảo đảm người duyệt xác nhận đúng nội dung và phiên bản.
7. Bảo toàn lịch sử sự kiện, tính toàn vẹn, quyền truy cập, bảo mật dữ liệu và thời hạn lưu trữ.
8. Thiết kế retry, replay, idempotency, xử lý lỗi và đối soát mà không tạo chứng từ hoặc bút toán trùng.
9. Xây dựng bộ kiểm thử và bằng chứng nghiệm thu cho workflow tự động hóa trong triển khai ERP.

## 1. Vì sao phải truy vết từng lần xử lý?

Trong ERP, một workflow có thể tự động tiếp nhận yêu cầu, đọc dữ liệu, kiểm tra điều kiện, tính toán, gọi mô hình hoặc bộ quy tắc, đề xuất hành động, xin phê duyệt và tạo chứng từ. Nếu chỉ lưu kết quả cuối cùng, doanh nghiệp sẽ khó trả lời:

- Chứng từ này được tạo từ yêu cầu nào?
- Tại thời điểm chạy, hệ thống đã đọc những trường dữ liệu nào và giá trị ra sao?
- Quy tắc hoặc mô hình phiên bản nào đã tạo ra đề xuất?
- Dữ liệu tham chiếu có hiệu lực tại thời điểm đó là phiên bản nào?
- Ai đã phê duyệt, phê duyệt trong vai trò gì và đã xem nội dung nào?
- Có người sửa đầu vào hoặc kết quả sau khi phê duyệt không?
- Workflow có chạy lại do timeout hoặc thông điệp được gửi lặp không?
- Chứng từ có được tạo một lần hay nhiều lần?
- Khi có sai lệch, có thể tái dựng đường đi từ đầu vào đến kết quả không?

Một bản ghi “đã hoàn tất” hoặc một dòng log “success” không trả lời được các câu hỏi đó. Muốn kiểm toán, điều tra sự cố, xử lý tranh chấp và cải tiến tự động hóa, cần lưu **hồ sơ của từng lần thực thi** (execution record/run record) và liên kết nó với các bản ghi nghiệp vụ.

Trong module ERP_IMPLEMENTATION, nội dung này gắn với thiết kế quy trình, tích hợp, phân quyền, kiểm thử liên phòng ban, kiểm soát dữ liệu, chuyển đổi hệ thống và bàn giao vận hành. Hồ sơ truy vết phải tồn tại xuyên qua các môi trường và giai đoạn: từ SIT/UAT tới PROD, từ workflow run tới chứng từ, từ lần chạy ban đầu tới lần retry hoặc xử lý ngoại lệ.

**Nguyên tắc cốt lõi:** một kết quả nghiệp vụ cần truy được về **đầu vào, logic có hiệu lực, lần thực thi, đề xuất, người/cấp phê duyệt và chứng từ đầu ra**. Những thành phần đó phải có định danh, phiên bản, dấu thời gian và quan hệ liên kết rõ ràng.

## 2. Phân biệt các đối tượng cần lưu

Không nên gom tất cả vào một bảng “workflow log”. Mỗi loại đối tượng có vòng đời và ý nghĩa khác nhau.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Workflow definition | Định nghĩa luồng, các bước, điều kiện và nhánh | Quy trình duyệt đề nghị mua hàng |
| Workflow definition version | Phiên bản định nghĩa đã phát hành | WF-PR-3.2 |
| Workflow run | Một lần thực thi cụ thể của workflow | RUN-2026-004812 |
| Business transaction | Giao dịch nghiệp vụ gốc làm workflow khởi phát | PR-2026-00125 |
| Input snapshot | Dữ liệu đầu vào đã được chụp/định danh tại thời điểm xử lý | Snapshot của PR và dữ liệu ngân sách |
| Rule/model artifact | Phiên bản quy tắc, mô hình hoặc thành phần tự động hóa | RULE-BUDGET-2.1 hoặc MODEL-CLASSIFY-5 |
| Recommendation/proposal | Kết quả đề xuất của hệ thống | Đề nghị chuyển tới cấp duyệt tiếp theo |
| Approval event | Quyết định của người/cấp có thẩm quyền | APPROVED bởi quản lý trung tâm chi phí |
| ERP document | Chứng từ nghiệp vụ được tạo hoặc cập nhật | PR, PO, journal, invoice, payment |
| Evidence artifact | Tệp, báo cáo, chữ ký, log hoặc bằng chứng liên quan | Biên bản báo giá, kết quả đối soát |
| Execution event | Một sự kiện trong quá trình chạy | INPUT_VALIDATED, RULE_EVALUATED, APPROVAL_GRANTED |
| Exception/override | Lỗi, ngoại lệ hoặc can thiệp thủ công | Người dùng thay đổi đề xuất và ghi lý do |

Một workflow run có thể tạo nhiều event, nhiều recommendation và nhiều ERP document. Một ERP document có thể được tham chiếu bởi nhiều workflow run trong các giai đoạn khác nhau, ví dụ run tạo đề nghị và run sau đó cập nhật trạng thái phê duyệt. Quan hệ phải được mô hình hóa rõ, không mặc định một run chỉ có một chứng từ.

### Không nhầm các mã định danh

- workflow_id: định danh loại quy trình.
- workflow_version: phiên bản định nghĩa quy trình.
- run_id: định danh duy nhất của một lần chạy.
- transaction_id: định danh giao dịch nghiệp vụ.
- correlation_id: liên kết các thành phần và thông điệp trong cùng một luồng xuyên hệ thống.
- event_id: định danh duy nhất của một sự kiện.
- document_id: định danh chứng từ ERP.
- approval_id: định danh quyết định phê duyệt.
- idempotency_key: khóa giúp nhận diện yêu cầu lặp và ngăn tạo hiệu ứng nghiệp vụ nhiều lần.

Một mã không nên được dùng thay cho tất cả. run_id khác transaction_id: cùng một giao dịch có thể có nhiều lần chạy do retry hợp lệ, chạy lại sau sửa dữ liệu hoặc quy trình tái xử lý được phê duyệt.

## 3. Mô hình truy vết từ đầu vào đến chứng từ

Một luồng tham khảo:

~~~mermaid
flowchart TD
    A["Giao dịch nghiệp vụ / Trigger"] --> B["Input snapshot và nguồn dữ liệu"]
    B --> C["Workflow definition + version"]
    C --> D["Rule/model/prompt/schema version"]
    D --> E["Thực thi và execution events"]
    E --> F["Recommendation / Proposal"]
    F --> G{"Có cần phê duyệt?"}
    G -->|"Có"| H["Approval request gắn với proposal version"]
    H --> I["Approval event: approve/reject/return"]
    G -->|"Không, được phép tự động"| J["Policy gate tự động"]
    I --> K["Tạo/cập nhật chứng từ ERP"]
    J --> K
    K --> L["ERP document ID + document version"]
    L --> M["Đối soát, evidence và audit trail"]
~~~

Các bước phải liên kết bằng ID ổn định. Nếu workflow gọi nhiều dịch vụ, mỗi dịch vụ có thể tạo event riêng nhưng phải giữ correlation_id hoặc quan hệ cha–con để truy vết xuyên hệ thống.

### Đường truy vết hai chiều

**Từ chứng từ về nguồn:**

ERP document → run_id → proposal → approval event → input snapshot → rule/model/workflow version.

**Từ đầu vào đến kết quả:**

Business transaction → trigger event → run_id → execution events → recommendation → approval → ERP document.

Hai hướng đều cần thiết. Kế toán thường bắt đầu từ chứng từ để hỏi tại sao bút toán được tạo; đội vận hành có thể bắt đầu từ run lỗi để tìm chứng từ nào bị ảnh hưởng.

## 4. Ghi nhận đầu vào: snapshot, reference và dữ liệu phát sinh

Đầu vào của workflow không chỉ là payload người dùng gửi lúc khởi chạy. Nó có thể gồm:

- Dữ liệu giao dịch ERP: mã yêu cầu, pháp nhân, nhà cung cấp, mặt hàng, số tiền.
- Dữ liệu master: tài khoản, nhóm hàng, điều khoản thanh toán, trung tâm chi phí.
- Dữ liệu tham chiếu: tỷ giá, ngân sách, hạn mức, danh mục thuế, lịch làm việc.
- Trạng thái quy trình: bước hiện tại, người yêu cầu, cấp duyệt.
- Tệp đính kèm: báo giá, hợp đồng, hóa đơn, biên bản nghiệm thu.
- Dữ liệu tích hợp: phản hồi WMS/MES, trạng thái cổng ngoài, dữ liệu đối soát.
- Tham số runtime: thời gian chạy, locale, timezone, company scope, environment.

Nếu chỉ lưu ID bản ghi, sau này bản ghi gốc có thể đã bị sửa. Khi điều tra một quyết định lịch sử, cần biết **giá trị thực sự mà workflow đã sử dụng tại thời điểm đó**.

### Ba cách lưu đầu vào

| Cách | Cách làm | Ưu điểm | Hạn chế |
|---|---|---|---|
| Snapshot đầy đủ | Lưu bản sao có cấu trúc của các trường đã dùng | Có thể tái dựng nội dung đã xử lý | Tốn dung lượng, phải bảo vệ dữ liệu và kiểm soát bản sao |
| Reference có version | Lưu ID, version và thời điểm của nguồn bất biến/versioned | Giảm trùng lặp, liên kết được nguồn chuẩn | Chỉ tái dựng được nếu nguồn giữ lịch sử đầy đủ |
| Hybrid | Snapshot các trường quyết định; tham chiếu các hồ sơ/tệp lớn | Cân bằng truy vết và dung lượng | Cần quy tắc rõ trường nào snapshot, trường nào reference |

Không phải lúc nào cũng cần sao chép toàn bộ hồ sơ nhân sự, khách hàng hoặc nhà cung cấp vào run record. Chỉ lưu những trường cần thiết để chứng minh quyết định, cùng tham chiếu và phiên bản của nguồn. Tuân thủ nguyên tắc tối thiểu hóa dữ liệu và chính sách lưu trữ.

### Input manifest

Mỗi run nên có một danh sách đầu vào (input manifest) gồm:

- Tên nguồn và hệ thống nguồn.
- ID bản ghi, phiên bản hoặc thời điểm snapshot.
- Các trường đã sử dụng và giá trị snapshot tương ứng nếu cần.
- Mã tệp, document ID, revision hoặc content hash.
- Thời điểm lấy dữ liệu và timezone.
- Phương thức lấy: API, event, batch, người dùng nhập hoặc hệ thống tính.
- Phạm vi pháp nhân, đơn vị, kỳ kế toán và môi trường.
- Trạng thái validation và lỗi dữ liệu.
- Phân loại dữ liệu, quyền truy cập và chính sách retention.

### Dữ liệu thay đổi giữa lúc chạy

Giả sử workflow kiểm tra ngân sách tại thời điểm 09:00, sau đó ngân sách được điều chỉnh lúc 09:05 trước khi quản lý phê duyệt lúc 09:10. Hồ sơ phải cho biết:

- Workflow đã dùng phiên bản ngân sách nào.
- Quyết định phê duyệt được đưa ra dựa trên snapshot nào.
- Có quy tắc yêu cầu kiểm tra lại khi đầu vào thay đổi hay không.
- Nếu thay đổi làm kết quả không còn hợp lệ, run được dừng, tính lại hoặc xin phê duyệt lại thế nào.

Không được âm thầm thay snapshot cũ bằng dữ liệu mới trong run đã hoàn tất. Nếu cần xử lý lại, tạo run mới hoặc event re-evaluation liên kết với run cũ, giữ nguyên lịch sử.

## 5. Lưu phiên bản workflow definition

Workflow definition mô tả thứ tự bước, điều kiện, vai trò, nhánh ngoại lệ, SLA và hành động. Chỉ ghi workflow_name = Purchase Approval là chưa đủ, vì logic có thể đã thay đổi.

Một bản ghi run cần giữ:

- workflow_id và workflow_version.
- Release/configuration package đã triển khai.
- Mã schema của workflow input/output.
- Môi trường chạy và tenant/company scope.
- Ngày hiệu lực của phiên bản.
- Phiên bản component/subflow được gọi.
- Các feature flag có ảnh hưởng kết quả.
- Người hoặc pipeline phát hành phiên bản.
- Tham chiếu tới approval/change request đã duyệt phiên bản.

### Vì sao cần version bất biến?

Nếu WF-PR v3.2 yêu cầu hai cấp duyệt, còn v3.3 thêm một cấp cho khoản chi trên ngưỡng, thì run cũ phải được hiểu theo v3.2. Không sửa definition v3.2 tại chỗ để thay đổi logic lịch sử.

Nên áp dụng:

- Phiên bản đã phát hành là bất biến về mặt nội dung.
- Thay đổi tạo phiên bản mới hoặc revision có định danh mới.
- Mỗi run ghi phiên bản thực sự đã thực thi.
- Có ngày hiệu lực và môi trường triển khai.
- Có quan hệ supersedes giữa phiên bản cũ và mới.
- Rollback ghi nhận phiên bản được triển khai lại; không xóa lịch sử release.

## 6. Lưu phiên bản quy tắc nghiệp vụ

Nhiều workflow ERP không dùng mô hình AI mà dùng các quy tắc xác định: ngưỡng giá trị, loại hàng, pháp nhân, hạn mức, thuế, ngày hiệu lực, điều kiện duyệt hoặc kiểm tra dữ liệu.

Mỗi lần đánh giá quy tắc cần biết:

- Rule ID và rule version.
- Nội dung/biểu thức hoặc tham chiếu tới artifact bất biến.
- Ngày hiệu lực, ngày hết hiệu lực và timezone.
- Phạm vi pháp nhân, đơn vị, giao dịch và dữ liệu.
- Bộ tham số hoặc bảng quyết định đã được sử dụng.
- Thứ tự ưu tiên khi nhiều rule cùng khớp.
- Kết quả đánh giá, lý do/điều kiện khớp có thể giải thích.
- Người phê duyệt và change request.
- Phiên bản rule engine/runtime nếu có ảnh hưởng.

### Ví dụ rule theo ngưỡng

Giả sử trong bài kiểm thử, quy tắc giả định là:

- PR đến 50 triệu VND: quản lý đơn vị duyệt.
- PR trên 50 triệu đến 200 triệu VND: quản lý đơn vị và giám đốc tài chính duyệt.
- PR trên 200 triệu VND: cần thêm cấp phê duyệt theo ma trận được duyệt.

Một run xử lý PR 80 triệu cần lưu rule version đã dùng, ngưỡng 50/200 triệu, pháp nhân, loại giao dịch và các cấp duyệt được xác định. Nếu ngưỡng thay đổi vào tháng sau, run cũ vẫn phải truy ra đúng phiên bản và điều kiện lúc nó chạy.

Các số tiền trên chỉ là giả định cho ví dụ. Quyền và ngưỡng thực tế phải dựa trên chính sách ủy quyền được doanh nghiệp phê duyệt.

### Rule decision trace

Có thể lưu một dấu vết đánh giá ngắn gọn:

~~~json
{
  "ruleId": "PR-APPROVAL-TIER",
  "ruleVersion": "2.4",
  "evaluationId": "EVAL-004812",
  "effectiveAt": "2026-12-15T09:00:00+07:00",
  "inputs": {
    "entity": "TM01",
    "amount": 80000000,
    "currency": "VND",
    "costCenter": "CC-120"
  },
  "matchedCondition": "amount > 50000000 && amount <= 200000000",
  "result": {
    "approvalLevels": ["UNIT_MANAGER", "FINANCE_DIRECTOR"]
  }
}
~~~

Đây là dữ liệu minh họa. Không lưu dữ liệu nhạy cảm vượt nhu cầu. Biểu thức/condition cần có schema và cách diễn giải thống nhất để audit có thể hiểu được mà không phụ thuộc vào một màn hình runtime đã thay đổi.

## 7. Lưu phiên bản mô hình, prompt và thành phần AI

Nếu workflow dùng mô hình học máy hoặc AI để phân loại, trích xuất, chấm điểm, dự báo hay tạo đề xuất, cần lưu đủ thông tin để nhận diện chính xác thành phần đã tạo kết quả.

Tối thiểu có thể gồm:

- Nhà cung cấp/model family và model identifier.
- Model version hoặc deployment/version được nhà cung cấp công bố.
- Mã phiên bản endpoint/deployment nếu model được phục vụ nội bộ.
- Prompt template/system instruction version do tổ chức quản lý.
- Phiên bản schema đầu vào và đầu ra.
- Tham số suy luận có ảnh hưởng kết quả, ví dụ temperature, top_p, max tokens nếu áp dụng.
- Phiên bản công cụ/function/API được mô hình gọi.
- Bộ dữ liệu hoặc kho tri thức truy xuất, phiên bản/index snapshot và các tài liệu được sử dụng.
- Thời điểm gọi, request/response ID của nhà cung cấp nếu được phép lưu.
- Kết quả đầu ra nguyên bản hoặc bản lưu có kiểm soát.
- Bước validation và hậu xử lý.
- Ngưỡng tin cậy, policy gate và lý do chuyển người duyệt.
- Người phê duyệt việc đưa model/prompt version vào vận hành.

### Phân biệt model version và prompt version

Cùng một model nhưng prompt template khác có thể tạo kết quả khác. Cùng một prompt nhưng model deployment khác cũng có thể thay đổi hành vi. Do đó không thể chỉ lưu model_name hoặc AI = true.

Một hồ sơ nên lưu riêng:

| Thành phần | Định danh cần lưu |
|---|---|
| Model | Provider, model ID, version/deployment |
| Prompt/template | Prompt ID, version, content hash |
| Input schema | Schema ID/version |
| Output schema | Schema ID/version |
| Tool definitions | Tool/API version và quyền được cấp |
| Retrieval corpus | Corpus/index version, document IDs/revisions |
| Runtime | Service build, inference parameters, region nếu có ý nghĩa |
| Policy | Guardrail/validation policy version |
| Result | Output ID, content hash, status và thời điểm |

### Khả năng tái lập kết quả của mô hình

Không nên hứa rằng mọi mô hình đều có thể tái tạo đầu ra giống hệt chỉ bằng cách lưu model name và prompt. Dịch vụ mô hình có thể được cập nhật, có tính không xác định, dùng dữ liệu phụ thuộc thời điểm hoặc không cung cấp quyền pin version.

Cần phân biệt:

- **Traceability:** biết thành phần và dữ liệu đã dùng.
- **Reproducibility:** có thể chạy lại để tạo kết quả tương đương theo điều kiện xác định.
- **Deterministic replay:** chạy lại cho cùng đầu ra chính xác; chỉ khả thi khi toàn bộ thành phần hỗ trợ tính xác định.
- **Decision reconstruction:** tái dựng bằng chứng và điều kiện dẫn đến quyết định, kể cả khi model không thể tạo lại từng token.

Nếu nhà cung cấp không cho pin model version, lưu identifier/deployment, thời điểm, response ID, tham số và thông tin phiên bản được cung cấp; ghi rõ giới hạn tái lập. Không giả vờ rằng một nhãn model chung bảo đảm đầu ra lịch sử có thể được tái tạo.

### Không lưu suy luận nội bộ không cần thiết

Để kiểm toán quyết định AI, nên lưu **đầu ra, dữ liệu đầu vào được phép, tài liệu nguồn, điều kiện/feature có ảnh hưởng, điểm số hoặc lý do có thể giải thích, validation và quyết định của người duyệt**. Không cần lưu hoặc yêu cầu mô hình tiết lộ chuỗi suy nghĩ nội bộ. Bằng chứng phải phục vụ giải thích và trách nhiệm, không phải thu thập mọi nội dung kỹ thuật không cần thiết.

## 8. Lưu dữ liệu truy xuất và tài liệu tham chiếu

Một workflow có thể dùng quy định, hợp đồng, bảng giá, chính sách hoặc hồ sơ nhà cung cấp để đưa ra đề xuất. Chỉ lưu tên tài liệu là chưa đủ nếu nội dung tài liệu có thể thay đổi.

Với mỗi tài liệu tham chiếu, lưu:

- Document ID và hệ thống/kho nguồn.
- Revision/version hoặc content hash.
- Tên tài liệu, loại và phân loại dữ liệu.
- Ngày phát hành/ngày hiệu lực nếu có.
- Phần/trang/đoạn hoặc vùng trích xuất đã được sử dụng.
- Thời điểm truy xuất và phiên bản index nếu dùng tìm kiếm.
- Kết quả trích xuất/OCR và trạng thái kiểm tra nếu cần.
- Quyền truy cập và điều kiện retention.
- Liên kết tới run, proposal và quyết định.

### Retrieval snapshot

Nếu AI hoặc workflow dùng tìm kiếm tài liệu, cần lưu danh sách kết quả thực sự được đưa vào bước xử lý, không chỉ lưu truy vấn. Ví dụ:

- Query ID và nội dung truy vấn đã được phép lưu.
- Document IDs và revision.
- Chunk IDs hoặc đoạn trích đã dùng.
- Retrieval index/corpus version.
- Ranking/score nếu có ý nghĩa.
- Bộ lọc quyền truy cập và phạm vi pháp nhân.
- Thời điểm truy xuất.

Khi một tài liệu được sửa sau này, người kiểm toán vẫn có thể xác định workflow đã dùng revision nào. Nếu chỉ lưu URL trỏ tới tài liệu hiện tại, nội dung lịch sử có thể bị thay đổi mà không để lại dấu vết.

## 9. Lưu đề xuất và kết quả trung gian

Recommendation là **đề xuất của hệ thống**, chưa phải quyết định phê duyệt. Phải lưu nó như một đối tượng riêng, có phiên bản và trạng thái.

Một recommendation có thể chứa:

- Recommendation ID và version.
- Run ID và transaction ID.
- Kết quả đề xuất.
- Giá trị đầu vào/đầu ra cần thiết để hiểu kết quả.
- Rule/model/prompt version.
- Bằng chứng/tài liệu tham chiếu.
- Lý do hoặc điều kiện giải thích.
- Điểm tin cậy/score nếu được định nghĩa rõ.
- Validation result và policy gate.
- Các lựa chọn thay thế nếu có.
- Người/role được yêu cầu xem xét.
- Thời điểm tạo, hết hạn và trạng thái.

### Đề xuất thay đổi phải có version mới

Nếu người dùng sửa đề xuất từ 80 triệu xuống 75 triệu hoặc thay nhà cung cấp, không sửa đè bản cũ. Tạo revision mới, ghi người sửa, lý do, thời điểm và sự khác nhau. Quyết định phê duyệt cũ chỉ còn hiệu lực với đúng nội dung mà người duyệt đã xác nhận; thay đổi trọng yếu có thể buộc phải xin phê duyệt lại.

### Phân biệt trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| GENERATED | Hệ thống vừa tạo đề xuất |
| VALIDATED | Đã qua các kiểm tra kỹ thuật/nghiệp vụ được định nghĩa |
| PENDING_REVIEW | Chờ người có quyền xem |
| APPROVED | Được phê duyệt theo đúng phạm vi |
| REJECTED | Bị từ chối |
| RETURNED | Trả lại để bổ sung hoặc sửa |
| EXPIRED | Hết thời hạn hiệu lực |
| SUPERSEDED | Đã có phiên bản mới thay thế |
| CANCELLED | Bị hủy theo quy trình |
| EXECUTED | Hành động đã được thực thi và liên kết chứng từ |

Không dùng APPROVED cho kết quả model chỉ vì score vượt ngưỡng. Nếu chính sách cho phép tự động phê duyệt một số trường hợp, phải ghi rõ policy version, phạm vi được ủy quyền và sự kiện auto-approval riêng.

## 10. Lưu quyết định phê duyệt có thẩm quyền

Approval event phải chứng minh **ai quyết định, quyết định điều gì, dựa trên phiên bản nào, trong thẩm quyền nào và vào thời điểm nào**.

### Các trường cần lưu

| Trường | Nội dung |
|---|---|
| Approval ID | Mã duy nhất |
| Run/transaction ID | Liên kết tới lần chạy và giao dịch |
| Proposal ID/version | Đúng phiên bản được xem xét |
| Payload/document hash | Dấu kiểm tra nội dung được phê duyệt |
| Approver identity | Danh tính người phê duyệt |
| Role/authority | Vai trò và phạm vi ủy quyền tại thời điểm duyệt |
| Decision | Approve, reject, return, delegate hoặc conditional approve |
| Decision timestamp | Thời gian có timezone |
| Authentication context | Mức xác thực/phương thức ký theo chính sách |
| Comment/reason | Lý do, điều kiện và ghi chú |
| Delegation | Người ủy quyền, người nhận ủy quyền, thời hạn |
| SoD check | Kết quả kiểm tra phân tách nhiệm vụ |
| Approval policy version | Phiên bản ma trận thẩm quyền/workflow |
| Evidence | Chữ ký, log xác thực hoặc biên bản liên quan |

Không nên chỉ lưu tên hiển thị nếu hệ thống có user ID ổn định và identity provider. Tên có thể thay đổi hoặc trùng; cần giữ định danh tài khoản và thông tin vai trò/ủy quyền đã có hiệu lực tại thời điểm quyết định.

### Phê duyệt phải gắn với nội dung cụ thể

Nếu người duyệt đã phê duyệt proposal version 2, sau đó người lập thay đổi số tiền hoặc tài khoản, phê duyệt cũ không được tự động áp dụng cho proposal version 3. Có thể dùng hash hoặc snapshot của payload quan trọng để chứng minh nội dung đã duyệt.

Một cơ chế có thể:

1. Tạo proposal version.
2. Tính fingerprint/hash trên payload chuẩn hóa và tập tài liệu liên quan.
3. Gửi đúng version đó tới người duyệt.
4. Khi người duyệt xác nhận, ghi approval event cùng proposal version/hash.
5. Nếu nội dung thay đổi, tạo version mới và đánh giá lại yêu cầu phê duyệt.
6. Chỉ thực thi khi trạng thái approval còn hiệu lực và fingerprint khớp.

Hash giúp phát hiện thay đổi nội dung nếu quy trình tính và xác minh đúng. Nó không tự chứng minh người ký là ai, nội dung đúng về pháp lý hay nguồn dữ liệu đáng tin. Cần kết hợp xác thực, phân quyền, chữ ký/audit và quản lý khóa.

### Từ chối và trả lại cũng là bằng chứng

Không xóa yêu cầu bị từ chối. Lưu lý do, người quyết định, thời gian, nội dung được xem và bước tiếp theo. Một đề xuất bị trả lại có thể được sửa và tạo phiên bản mới; lịch sử từ chối/trả lại giúp giải thích toàn bộ quá trình.

## 11. Liên kết chứng từ ERP được tạo hoặc cập nhật

Khi workflow tạo chứng từ, cần lưu tham chiếu tới bản ghi ERP và trạng thái sau khi ghi.

Ví dụ một workflow phê duyệt mua hàng có thể tạo:

- Purchase requisition (PR).
- Purchase order (PO).
- Phiếu nhận hàng.
- Bút toán hoặc khoản phải trả.
- Yêu cầu thanh toán.
- Chứng từ điều chỉnh hoặc hủy.

Mỗi liên kết nên có:

- ERP system/instance và environment.
- Company/legal entity.
- Document type và document ID.
- Document number hiển thị nếu có.
- Document version/revision.
- Trạng thái nghiệp vụ.
- Thời điểm tạo/cập nhật.
- Run ID và correlation ID.
- Quan hệ created_by_run, updated_by_run, supersedes, reverses hoặc references.
- Kết quả commit và transaction reference.

### Không chỉ lưu số chứng từ hiển thị

Số chứng từ có thể được đánh lại, trùng giữa pháp nhân hoặc thay đổi theo kỳ. Dùng document ID ổn định và lưu cả company/entity scope, document type và instance. Nếu chứng từ được tạo ở hệ thống ngoài, lưu external reference và trạng thái xác nhận.

### Một run tạo nhiều chứng từ

Ví dụ workflow thanh toán có thể tạo một payment batch và nhiều payment instructions. Phải lưu quan hệ cha–con và phân bổ tới hóa đơn. Không chỉ ghi một document_id của lô nếu các lệnh con có trạng thái khác nhau.

### Chứng từ bị sửa sau khi tạo

Nếu chứng từ ERP được chỉnh sửa sau khi workflow hoàn tất, cần biết:

- Ai sửa và thời điểm.
- Field nào thay đổi.
- Giá trị trước/sau hoặc revision tham chiếu.
- CR/approval nào cho phép sửa.
- Có cần chạy lại workflow, phê duyệt hoặc đối soát không?

Workflow run cũ không nên bị thay đổi để phản ánh nội dung mới. Ghi event cập nhật mới và liên kết với document revision hiện tại.

## 12. Thiết kế event log và audit trail

Execution event ghi lại các bước thực sự đã xảy ra. Audit trail ghi lại hành động có ý nghĩa đối với trách nhiệm, quyền và tính toàn vẹn. Hai loại có thể dùng cùng nền tảng lưu trữ nhưng không phải mọi log kỹ thuật đều là audit record.

### Event record tối thiểu

- Event ID.
- Run ID, workflow ID/version và transaction ID.
- Event type/name.
- Timestamp UTC và/hoặc timezone nghiệp vụ.
- Actor: user, service identity, model component hoặc scheduler.
- Source system/component.
- Correlation ID và parent event ID.
- Input/output reference hoặc payload hash.
- Result/status và error code.
- Event schema version.
- Environment, entity/company scope.
- Security classification và retention class.

### Ví dụ timeline

| Thời điểm | Event | Actor | Kết quả |
|---|---|---|---|
| 09:00:00 | RUN_STARTED | ERP scheduler | RUN-4812 |
| 09:00:01 | INPUT_SNAPSHOT_CREATED | ERP workflow | Snapshot S-4812 |
| 09:00:02 | RULE_EVALUATED | Rule engine | RULE-2.4, matched |
| 09:00:03 | PROPOSAL_CREATED | Workflow service | Proposal P-4812 v1 |
| 09:02:10 | APPROVAL_REQUESTED | Workflow service | Gửi quản lý đơn vị |
| 09:08:42 | APPROVAL_GRANTED | User U-120 | Duyệt proposal v1 |
| 09:08:43 | ERP_DOCUMENT_CREATED | ERP service | PR-2026-00125 |
| 09:08:44 | RUN_COMPLETED | Workflow service | SUCCESS |

Thời gian trong bảng chỉ là ví dụ. Trong hệ thống thật, cần lưu timestamp có timezone hoặc UTC, đồng bộ đồng hồ giữa các thành phần và xử lý thứ tự event khi bản tin đến trễ.

### Append-only và correction event

Đối với audit quan trọng, ưu tiên mô hình chỉ thêm sự kiện (append-only) hoặc cơ chế bảo vệ chống sửa/xóa theo chính sách. Nếu phát hiện bản ghi sai, tạo correction event có lý do và người chịu trách nhiệm; không âm thầm sửa log cũ.

Không phải mọi log kỹ thuật cần lưu vĩnh viễn. Phải phân loại log vận hành, audit, security, dữ liệu giao dịch và bằng chứng pháp lý, mỗi loại có retention và quyền truy cập riêng.

## 13. Tính toàn vẹn và khả năng chứng minh bằng chứng

Cần đảm bảo hồ sơ truy vết không bị thay đổi ngoài kiểm soát. Một số biện pháp:

- Hash nội dung đầu vào, proposal, tài liệu và payload phê duyệt.
- Version hóa schema và artifact.
- Ghi event theo thứ tự và lưu dấu thời gian đáng tin cậy.
- Kiểm soát quyền sửa/xóa, có audit truy cập.
- Dùng storage có retention lock/WORM nếu chính sách và hệ thống hỗ trợ.
- Ký hoặc đóng dấu bằng chứng theo cơ chế được phê duyệt khi cần.
- Sao lưu và kiểm thử khôi phục.
- Kiểm tra tính toàn vẹn định kỳ.
- Lưu liên kết từ event tới nguồn và chứng từ.

### Hash không thay thế nguồn gốc

Hash có thể cho thấy một payload hiện tại giống hoặc khác payload đã ghi nhận nếu dữ liệu gốc và thuật toán được giữ đúng. Nhưng hash đơn lẻ không chứng minh:

- Ai đã tạo dữ liệu.
- Dữ liệu ban đầu có đúng không.
- Người phê duyệt có thẩm quyền không.
- Tài liệu có nguồn hợp pháp không.
- Bản ghi chưa bị thay trước khi tính hash.

Vì vậy, hash cần đi cùng identity, timestamp, source reference, access control, audit và quy trình phê duyệt.

### Chuẩn hóa trước khi hash

Nếu JSON được serialize với thứ tự field khác nhau, cùng nội dung logic có thể tạo hash khác. Cần định nghĩa canonicalization: thứ tự key, encoding, format ngày giờ, số thập phân, null/empty và quy tắc biểu diễn tiền tệ. Lưu phiên bản canonicalization/schema để sau này tính lại nhất quán.

## 14. Retry, replay và ngăn xử lý trùng

Workflow có thể timeout sau khi gọi ERP, nhận thông điệp lặp, hoặc chạy lại sau sự cố. Nếu mỗi lần chạy đều tạo chứng từ mới, doanh nghiệp có thể tạo PO, hóa đơn, payment hoặc bút toán trùng.

### Phân biệt các khái niệm

- **Retry:** thử lại một bước thất bại hoặc không nhận được phản hồi.
- **Replay:** phát lại sự kiện/đầu vào để tái xử lý theo mục tiêu được kiểm soát.
- **Re-run:** khởi tạo một workflow run mới cho cùng giao dịch.
- **Resume:** tiếp tục run từ trạng thái đã lưu.
- **Compensation:** tạo hành động nghiệp vụ bù/đảo khi không thể rollback kỹ thuật đơn giản.
- **Idempotency:** cùng một yêu cầu logic được xử lý nhiều lần nhưng không tạo hiệu ứng nghiệp vụ lặp ngoài ý muốn.

### Khóa idempotency

Có thể xây dựng khóa từ:

~~~text
business_transaction_id + action_type + target_document_type + action_version
~~~

Ví dụ, cùng PR chỉ được tạo một PO cho một lần phát hành cụ thể. Nếu người dùng thật sự cần tạo một phiên bản PO mới hoặc một hành động mới, phải có version/action ID mới và được phê duyệt.

Không dùng riêng timestamp hoặc random run ID làm idempotency key, vì mỗi lần retry sẽ có giá trị khác và không nhận diện được yêu cầu trùng.

### Trình tự xử lý an toàn

1. Ghi nhận yêu cầu và idempotency key.
2. Kiểm tra key đã có kết quả hay đang xử lý.
3. Nếu đã hoàn tất, trả lại tham chiếu kết quả trước đó.
4. Nếu đang xử lý, không tạo hành động thứ hai; trả trạng thái đang chờ.
5. Nếu thất bại trước khi có side effect, retry theo chính sách.
6. Nếu không rõ ERP đã commit hay chưa, truy vấn theo transaction/reference trước khi gửi lại.
7. Nếu đã tạo chứng từ, liên kết run hiện tại với chứng từ đó hoặc tạo hành động bù theo phê duyệt; không tạo bản sao.

### Giao dịch phân tán

Workflow và ERP có thể nằm ở hai dịch vụ/cơ sở dữ liệu khác nhau. Một bước có thể gửi yêu cầu tạo chứng từ, ERP commit thành công nhưng phản hồi bị mất. Khi workflow retry, phải truy vấn bằng idempotency key hoặc external reference. Cần có cơ chế outbox/inbox, deduplication hoặc transaction boundary phù hợp để tránh mất/nhân đôi sự kiện.

Không giả định một transaction database bao trùm cả ERP, middleware, model service và ngân hàng.

## 15. Xử lý đầu vào thay đổi và phê duyệt hết hiệu lực

Một run có thể kéo dài nhiều giờ hoặc nhiều ngày. Trong thời gian đó, giao dịch, ngân sách, nhà cung cấp, hạn mức hoặc quy tắc có thể thay đổi.

Cần định nghĩa freshness policy:

- Đầu vào nào phải snapshot tại thời điểm trigger?
- Đầu vào nào phải kiểm tra lại ngay trước phê duyệt?
- Đầu vào nào phải kiểm tra lại trước khi tạo chứng từ?
- Khi version thay đổi, có tiếp tục run hay phải tính lại?
- Khi proposal đã được duyệt nhưng dữ liệu gốc thay đổi, approval còn hiệu lực không?
- Có giới hạn tuổi của đề xuất hoặc báo giá không?

### Ví dụ

PR 80 triệu được đề xuất theo ngân sách phiên bản BUD-12. Sau đó ngân sách được giảm và phiên bản BUD-13 có hiệu lực trước lúc phê duyệt. Tùy chính sách, workflow có thể:

1. Giữ snapshot BUD-12 và cho phê duyệt nếu quy tắc cho phép dùng ngân sách tại thời điểm yêu cầu; hoặc
2. Dừng, tạo đánh giá lại theo BUD-13 và xin phê duyệt lại.

Điều quan trọng là lựa chọn phải được định nghĩa trong policy version và lưu lại. Không để một bước tự động đọc dữ liệu mới trong khi bước khác vẫn dùng snapshot cũ mà không ghi nhận.

### Approval invalidation

Phải xác định những thay đổi nào làm mất hiệu lực phê duyệt, ví dụ:

- Số tiền thay đổi vượt dung sai.
- Nhà cung cấp hoặc tài khoản thụ hưởng thay đổi.
- Pháp nhân, cost center hoặc tài khoản kế toán thay đổi.
- Tài liệu/hợp đồng được thay thế.
- Quy tắc hoặc ma trận ủy quyền thay đổi.
- Đề xuất hết thời hạn.

Khi approval invalidated, ghi event, lý do, phiên bản bị ảnh hưởng và bước cần thực hiện lại.

## 16. Xử lý override và can thiệp thủ công

Tự động hóa không loại bỏ hoàn toàn ngoại lệ. Người dùng có thể cần điều chỉnh kết quả do dữ liệu chưa đầy đủ hoặc tình huống đặc biệt. Override phải được xem là một sự kiện có kiểm soát.

Ghi tối thiểu:

- Override ID và run ID.
- Giá trị hệ thống đề xuất.
- Giá trị người dùng thay đổi.
- Lý do và mã ngoại lệ.
- Người thực hiện và vai trò.
- Người duyệt override nếu yêu cầu.
- Thời gian, môi trường và phạm vi pháp nhân.
- Ảnh hưởng tới rule/model result.
- Quyết định tiếp tục, dừng hay chạy lại.
- Bằng chứng kèm theo.

### Không ghi đè kết quả tự động

Giữ recommendation ban đầu và tạo một bản override/revision mới. Điều này giúp đánh giá chất lượng mô hình/quy tắc, xác định nhóm lỗi dữ liệu và phát hiện override bất thường.

### Phân loại override

- Data correction: sửa dữ liệu sai theo quy trình master/data governance.
- Policy exception: chấp nhận ngoại lệ được cấp có thẩm quyền duyệt.
- Model override: không dùng đề xuất model và chuyển sang đánh giá thủ công.
- Technical recovery: vận hành viên khôi phục workflow theo runbook.
- Administrative action: hành động quản trị hệ thống có audit và giới hạn.

Không để người dùng có thể sửa đề xuất rồi vẫn dùng approval event cũ.

## 17. Quyền truy cập, dữ liệu nhạy cảm và tối thiểu hóa hồ sơ

Hồ sơ truy vết có thể chứa dữ liệu tài chính, nhân sự, khách hàng, nhà cung cấp, hợp đồng và thông tin cá nhân. Việc lưu nhiều hơn không mặc nhiên an toàn hơn.

### Nguyên tắc bảo vệ

- Chỉ lưu trường cần thiết để tái dựng và chứng minh quyết định.
- Phân loại dữ liệu và áp dụng retention theo loại hồ sơ.
- Mã hóa khi lưu và khi truyền.
- Phân quyền theo pháp nhân, vai trò và mục đích.
- Tách quyền đọc nội dung khỏi quyền quản trị hệ thống nếu phù hợp.
- Che/mask dữ liệu nhạy cảm trong log và giao diện hỗ trợ.
- Không lưu mật khẩu, token hoặc private key trong run record.
- Hạn chế tải xuống và xuất hồ sơ; audit hành động truy cập.
- Có quy trình legal hold và xóa theo chính sách.
- Kiểm soát bản sao trong backup, môi trường non-PROD và hệ thống analytics.

### Snapshot không có nghĩa lưu mọi thứ mãi mãi

Nếu dữ liệu gốc phải xóa hoặc ẩn danh theo yêu cầu hợp lệ, cần có quy trình xử lý bản snapshot, tài liệu và index liên quan. Tuy nhiên, hồ sơ kế toán hoặc kiểm toán có thể có thời hạn lưu riêng. Phải xác định nghĩa vụ pháp lý, hợp đồng và chính sách doanh nghiệp trước khi xóa hoặc giữ.

### Tách log vận hành khỏi hồ sơ audit

Log kỹ thuật có thể chứa stack trace, thông tin hệ thống và dữ liệu tạm. Audit record cần cấu trúc, có kiểm soát truy cập, retention và khả năng chứng minh. Không nên dùng log debug tự do làm hồ sơ kiểm toán chính thức.

## 18. Thiết kế schema hồ sơ truy vết

Một mô hình logic có thể chia thành các bảng/collection:

| Entity | Khóa chính | Quan hệ chính |
|---|---|---|
| workflow_definition | workflow_id | Có nhiều definition versions |
| workflow_version | workflow_id + version | Được nhiều runs sử dụng |
| workflow_run | run_id | Thuộc transaction, có events |
| input_snapshot | snapshot_id | Thuộc run, có source references |
| artifact_version | artifact_id + version | Rule/model/prompt/schema |
| run_artifact | run_id + artifact_id + version | Nêu artifact được dùng trong run |
| recommendation | recommendation_id + version | Thuộc run, có approval events |
| approval_event | approval_id | Tham chiếu proposal version/hash |
| execution_event | event_id | Thuộc run, liên kết correlation/parent |
| document_link | link_id | Liên kết run với ERP document |
| evidence_reference | evidence_id | Tài liệu, file, hash, revision |
| exception_override | override_id | Liên kết run và proposal |
| run_relation | relation_id | Parent/child/retry/replay/supersedes |

### Ví dụ hồ sơ run dạng JSON

~~~json
{
  "runId": "RUN-2026-004812",
  "workflow": {
    "id": "WF-PR-APPROVAL",
    "version": "3.2",
    "schemaVersion": "2"
  },
  "transaction": {
    "system": "ERP",
    "entity": "TM01",
    "type": "PURCHASE_REQUISITION",
    "id": "PR-2026-00125"
  },
  "environment": "UAT",
  "correlationId": "CORR-004812",
  "inputSnapshot": {
    "id": "SNAP-004812",
    "createdAt": "2026-12-15T09:00:01+07:00",
    "sourceVersion": "PR-REV-4",
    "contentHash": "sha256:example-hash",
    "references": [
      {
        "source": "BUDGET",
        "id": "BUD-TM01-2026",
        "version": "12"
      }
    ]
  },
  "artifacts": [
    {
      "type": "RULE",
      "id": "PR-APPROVAL-TIER",
      "version": "2.4"
    }
  ],
  "recommendation": {
    "id": "PROP-004812",
    "version": "1",
    "status": "PENDING_REVIEW"
  },
  "approval": {
    "id": "APR-004812",
    "proposalVersion": "1",
    "decision": "APPROVED",
    "approverId": "U-120",
    "authorityVersion": "AUTH-MATRIX-7"
  },
  "documents": [
    {
      "system": "ERP",
      "entity": "TM01",
      "type": "PURCHASE_REQUISITION",
      "id": "PR-2026-00125",
      "revision": "1"
    }
  ],
  "status": "COMPLETED"
}
~~~

Dữ liệu trên là ví dụ cấu trúc. contentHash giả lập, không phải hash có thể dùng để xác minh một tài liệu thật. Không đưa secret hoặc dữ liệu nhạy cảm không cần thiết vào record.

### Schema phải có version

Khi bổ sung trường hoặc thay kiểu dữ liệu, cần version schema và cách đọc dữ liệu cũ. Không đổi ý nghĩa một trường đang dùng mà không tăng version hoặc có migration tương thích. Các consumer báo cáo/audit cần hiểu schema tại thời điểm run.

## 19. Thời gian, thứ tự và đồng bộ giữa hệ thống

Một workflow có thể chạy qua ERP, middleware, rule engine, model service và hệ thống ngoài. Mỗi thành phần có đồng hồ và cách ghi thời gian khác nhau.

Cần lưu:

- Timestamp chuẩn UTC hoặc timestamp có timezone.
- Local business time nếu ngày giờ địa phương có ý nghĩa.
- Event received time và event occurred time nếu khác nhau.
- Source system và clock source khi cần.
- Sequence number hoặc version để xác định thứ tự trong cùng stream.
- Correlation ID và parent event ID.

Không dựa duy nhất vào thứ tự dòng log khi các event được xử lý bất đồng bộ. Một phản hồi có thể tới trễ dù hành động đã xảy ra trước đó. Cần phân biệt thời điểm sự kiện thực tế, thời điểm hệ thống nhận và thời điểm hệ thống ghi.

Với workflow liên quan ngày hiệu lực thuế, kỳ kế toán hoặc cutover, timezone và business calendar có thể quyết định kết quả. Phải lưu rõ múi giờ và quy tắc ngày làm việc.

## 20. Báo cáo, điều tra và truy vấn kiểm toán

Một hồ sơ truy vết tốt phải hỗ trợ các câu hỏi thực tế, không chỉ có nhiều trường dữ liệu.

### Các truy vấn cần đáp ứng

1. Từ document_id, tìm run, proposal, approval và input snapshot liên quan.
2. Từ run_id, liệt kê toàn bộ event theo thời gian và trạng thái.
3. Từ rule_version hoặc model_version, tìm các giao dịch đã dùng phiên bản đó.
4. Từ approver_id, tìm các quyết định trong phạm vi quyền và thời gian.
5. Từ transaction_id, tìm mọi run, retry, replay, override và chứng từ.
6. Tìm các run đã dùng dữ liệu tham chiếu cũ hoặc artifact sắp hết hiệu lực.
7. Tìm các chứng từ đã được tạo nhưng run chưa hoàn tất hoặc không có approval hợp lệ.
8. Tìm thông điệp lặp đã được deduplicated và giao dịch có nguy cơ tạo trùng.
9. Tìm run có đầu vào thay đổi sau khi proposal được phê duyệt.
10. Tìm các override theo người dùng, quy trình, pháp nhân và lý do.

### Ví dụ báo cáo lineage

| ERP document | Run ID | Input snapshot | Rule/model | Proposal | Approval | Kết quả |
|---|---|---|---|---|---|---|
| PR-2026-00125 | RUN-4812 | SNAP-4812 | RULE-2.4 | PROP-4812 v1 | APR-4812 | Đã tạo |
| PR-2026-00126 | RUN-4813 | SNAP-4813 | RULE-2.4 | PROP-4813 v1 | APR-4813 | Bị từ chối |
| PO-2026-00088 | RUN-4901 | SNAP-4901 | WF-PO-3.1 | PROP-4901 v2 | APR-4901 | Đã phát hành |

Các mã trong bảng chỉ minh họa. Báo cáo thực tế phải cho phép drill-down tới evidence và event, đồng thời tuân thủ quyền xem theo pháp nhân và dữ liệu.

## 21. Kiểm thử workflow traceability

Kiểm thử không chỉ xác nhận workflow chạy thành công. Cần chứng minh hồ sơ đủ để tái dựng mỗi lần xử lý và không bị sai lệch khi có lỗi.

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| TRACE-01 | Chạy workflow bình thường | Có run ID, input snapshot, artifact version, proposal, approval và document link |
| TRACE-02 | Sửa dữ liệu nguồn sau khi run hoàn tất | Snapshot cũ vẫn giữ đúng; thay đổi tạo revision/event mới |
| TRACE-03 | Rule version đổi giữa hai run | Mỗi run ghi đúng rule version đã dùng |
| TRACE-04 | Prompt/model deployment thay đổi | Hồ sơ run phân biệt model, prompt và runtime version |
| TRACE-05 | Proposal bị sửa sau khi phê duyệt | Approval cũ không tự áp dụng cho proposal version mới |
| TRACE-06 | Người không đủ quyền cố phê duyệt | Bị từ chối, ghi audit |
| TRACE-07 | Người lập tự duyệt | Bị chặn nếu SoD yêu cầu tách biệt |
| TRACE-08 | ERP commit nhưng phản hồi workflow timeout | Retry không tạo chứng từ thứ hai |
| TRACE-09 | Cùng trigger/event được gửi lặp | Idempotency/dedup ngăn xử lý nghiệp vụ trùng |
| TRACE-10 | Workflow replay có phê duyệt | Run mới liên kết run gốc, không xóa lịch sử |
| TRACE-11 | Tài liệu tham chiếu được sửa sau run | Run cũ vẫn trỏ đúng revision/content hash |
| TRACE-12 | Người dùng truy cập hồ sơ pháp nhân khác | Bị chặn theo phạm vi quyền |
| TRACE-13 | Export audit record | Có ID, version, thời gian, actor và liên kết chứng từ |
| TRACE-14 | Sửa/xóa event không đúng quyền | Bị chặn hoặc được ghi nhận theo cơ chế correction/audit |
| TRACE-15 | Khôi phục backup hồ sơ | Quan hệ run–event–document vẫn nhất quán |

### Tiêu chí PASS

- Từ chứng từ ERP có thể truy về đúng run và đầu vào đã dùng.
- Mỗi run có phiên bản workflow và artifact đủ nhận diện.
- Approval gắn đúng proposal version/payload.
- Event có actor, thời gian, trạng thái và correlation.
- Retry/replay không tạo hiệu ứng nghiệp vụ trùng.
- Hồ sơ bị giới hạn theo quyền và retention.
- Có thể truy xuất bằng chứng mà không cần secret hoặc quyền admin rộng.
- Các lỗi, override và correction được giữ trong lịch sử.

## 22. Vận hành, giám sát và xử lý sự cố

### Những chỉ số nên theo dõi

| KPI | Ý nghĩa |
|---|---|
| Traceability coverage | Tỷ lệ run có đủ input, artifact, approval và document link theo yêu cầu |
| Orphan document count | Chứng từ được tạo nhưng không có liên kết run/approval hợp lệ |
| Orphan run count | Run hoàn tất nhưng không liên kết giao dịch/chứng từ theo thiết kế |
| Missing artifact version | Run không ghi được rule/model/workflow version |
| Approval mismatch | Proposal version/hash không khớp quyết định |
| Duplicate execution prevented | Số yêu cầu lặp được idempotency/dedup chặn |
| Duplicate document incidents | Số chứng từ/bút toán trùng thực tế |
| Replay/retry rate | Tần suất chạy lại theo workflow và nguyên nhân |
| Override rate | Tỷ lệ đề xuất bị can thiệp thủ công |
| Evidence retrieval time | Thời gian truy xuất hồ sơ đầy đủ khi kiểm toán |
| Retention exceptions | Hồ sơ hết hạn hoặc legal hold chưa xử lý đúng |
| Audit access anomalies | Truy cập hồ sơ bất thường hoặc vượt phạm vi |

### Khi thiếu một phần hồ sơ

Ví dụ run tạo được chứng từ nhưng không lưu model version. Không nên tự điền model version hiện tại rồi coi hồ sơ đã đầy đủ. Cần:

1. Ghi nhận thiếu sót và phạm vi run bị ảnh hưởng.
2. Tìm bằng chứng từ release registry, inference log hoặc provider response metadata nếu còn.
3. Ghi rõ nguồn khôi phục và mức độ chắc chắn.
4. Nếu không thể xác định, đánh dấu VERSION_UNKNOWN hoặc trạng thái tương đương.
5. Đánh giá tác động tới quyết định và chứng từ.
6. Bổ sung kiểm soát để các run sau không tái diễn.
7. Giữ dấu vết việc bổ sung, không viết lại lịch sử như thể dữ liệu đã có từ đầu.

### Khi phát hiện chứng từ không có approval

Tạm dừng các bước tiếp theo có rủi ro, xác minh workflow, quyền và log ERP. Không tạo một approval hồi tố giả như đã xảy ra trước khi chứng từ được tạo. Nếu chính sách cho phép phê chuẩn/ratify sau sự kiện, phải ghi đó là quyết định hậu kiểm với thời điểm thật và xử lý theo thẩm quyền.

## 23. Bàn giao và lưu trữ dài hạn

Hồ sơ truy vết cần tồn tại qua các lần nâng cấp ERP, thay middleware, đổi nhà cung cấp mô hình và thay đổi đội vận hành.

Khi bàn giao, cần cung cấp:

- Data dictionary và schema version.
- Định nghĩa workflow/run/event và quan hệ ID.
- Danh mục artifact version và vị trí lưu.
- Quy tắc retention, legal hold, export và xóa.
- Quy trình tìm hồ sơ từ chứng từ và ngược lại.
- Hướng dẫn xử lý thiếu dữ liệu, retry, replay và correction.
- Quyền truy cập và vai trò hỗ trợ.
- Quy trình backup/restore và kiểm tra toàn vẹn.
- Danh sách tích hợp và owner của từng nguồn.
- Tiêu chí bàn giao và người xác nhận.

### Lưu trữ theo lớp

Có thể phân lớp:

- **Hot:** dữ liệu run đang chạy và mới hoàn tất, phục vụ vận hành.
- **Warm:** hồ sơ lịch sử thường cần truy vấn.
- **Archive:** hồ sơ dài hạn theo yêu cầu kế toán/kiểm toán/pháp lý.
- **Expired:** hồ sơ đã hết thời hạn lưu và đủ điều kiện xử lý theo chính sách.

Phân lớp không được làm mất quan hệ liên kết hoặc bằng chứng cần giữ. Khi chuyển archive, phải kiểm tra truy xuất, hash và quyền. Thời hạn cụ thể do pháp chế, kế toán, an toàn thông tin và chính sách doanh nghiệp xác định.

## 24. Mẫu checklist thiết kế hồ sơ truy vết

### Trước khi triển khai workflow

- [ ] Có workflow ID và version.
- [ ] Có định nghĩa transaction ID, run ID, correlation ID và event ID.
- [ ] Đã xác định input manifest và snapshot/reference policy.
- [ ] Có version của schema, rule/model/prompt/tool và policy liên quan.
- [ ] Có cơ chế lưu proposal version và validation result.
- [ ] Approval gắn với đúng proposal version/payload.
- [ ] Có document link và quan hệ chứng từ cha–con.
- [ ] Có idempotency key và retry/replay policy.
- [ ] Có audit event và correction procedure.
- [ ] Có phân loại dữ liệu, quyền, retention và legal hold.

### Trước khi nghiệm thu

- [ ] Truy từ chứng từ về được run, đầu vào và phiên bản logic.
- [ ] Truy từ transaction về được mọi run/retry/replay liên quan.
- [ ] Đầu vào lịch sử không bị thay đổi âm thầm.
- [ ] Model/rule/prompt version được lưu đúng.
- [ ] Approval có identity, authority, thời gian và nội dung được duyệt.
- [ ] Tài liệu tham chiếu có revision/hash.
- [ ] Chứng từ và bút toán không bị tạo trùng khi timeout/retry.
- [ ] Override, reject, return và correction đều có lịch sử.
- [ ] Người dùng chỉ truy cập hồ sơ trong phạm vi quyền.
- [ ] Backup/restore và truy xuất hồ sơ đã được kiểm tra.
- [ ] Runbook, dashboard và owner đã sẵn sàng.

## 25. Bài tập vận dụng

### Đề bài

Một doanh nghiệp triển khai workflow tự động phê duyệt đề nghị mua hàng (PR) cho pháp nhân TM01. Một run xử lý PR-2026-00125 có các thông tin:

- Số tiền đề nghị: 80.000.000 VND.
- Workflow definition: WF-PR-APPROVAL phiên bản 3.2.
- Rule: PR-APPROVAL-TIER phiên bản 2.4.
- Snapshot ngân sách: BUD-TM01-2026 phiên bản 12.
- Hệ thống tạo proposal PROP-004812 phiên bản 1.
- Quản lý đơn vị U-120 phê duyệt proposal v1.
- ERP tạo chứng từ PR-2026-00125 revision 1.
- Sau đó người lập thay đổi nhà cung cấp và số tiền trên đề nghị, nhưng vẫn cố sử dụng approval cũ.
- Một lần retry xảy ra vì workflow không nhận được phản hồi sau khi ERP đã tạo chứng từ.

**Yêu cầu:**

1. Liệt kê các định danh cần có để truy vết run từ PR-2026-00125 về đầu vào, rule, workflow, proposal và approval.
2. Xác định vì sao approval cũ không được tự động áp dụng sau khi nhà cung cấp và số tiền thay đổi.
3. Đề xuất cách ghi nhận proposal revision mới và yêu cầu phê duyệt lại.
4. Mô tả cách xử lý retry khi ERP đã commit chứng từ nhưng phản hồi bị timeout.
5. Nêu các trường input snapshot và artifact version cần lưu.
6. Đề xuất tối thiểu sáu test case kiểm chứng traceability, approval binding và idempotency.
7. Nêu các quyền và dữ liệu cần bảo vệ trong hồ sơ.

### Gợi ý tự đối chiếu

- Cần có workflow ID/version, run ID, transaction ID, snapshot ID/version, rule ID/version, proposal ID/version, approval ID, actor/authority, document ID/revision và correlation/event ID.
- Approval được gắn với proposal v1 và payload/hash của nội dung đó. Khi nhà cung cấp hoặc số tiền thay đổi, tạo proposal v2; đánh giá lại rule và ma trận thẩm quyền, không dùng approval cũ.
- Lưu proposal v1 và approval cũ như lịch sử; proposal v2 có input snapshot mới, lý do thay đổi, người sửa và approval mới nếu cần.
- Với timeout sau commit, truy vấn ERP theo idempotency key/external reference trước khi retry. Nếu chứng từ đã tồn tại, liên kết run hiện tại với chứng từ đó và trả kết quả trước, không tạo bản sao.
- Snapshot cần ghi các trường đã dùng, nguồn/version, thời điểm, pháp nhân, tiền tệ, nhà cung cấp, cost center, ngân sách và tài liệu tham chiếu.
- Test cần có: truy ngược từ document; rule version thay đổi; sửa proposal sau duyệt; người không đủ quyền duyệt; timeout sau commit; trigger gửi lặp; snapshot nguồn thay đổi; truy cập sai pháp nhân.
- Bảo vệ dữ liệu nhà cung cấp, thông tin tài chính, hồ sơ đính kèm, identity người duyệt và log; không lưu token/mật khẩu trong run record.

## 26. Ghi nhớ

Mỗi lần workflow ERP chạy phải có hồ sơ đủ để trả lời **đầu vào nào đã được dùng, logic phiên bản nào đã xử lý, hệ thống đề xuất điều gì, ai phê duyệt nội dung nào và chứng từ nào được tạo**. Muốn làm được điều đó, cần định danh riêng workflow, run, transaction, event, proposal, approval và ERP document; lưu snapshot hoặc tham chiếu có version; giữ lịch sử không bị ghi đè; và liên kết hai chiều từ chứng từ tới nguồn.

Hồ sơ phải bảo đảm tính toàn vẹn, quyền truy cập, bảo vệ dữ liệu, retention và khả năng phục hồi. Retry/replay cần idempotency và đối soát để không tạo giao dịch trùng. Với quy tắc hoặc mô hình, phải lưu đúng phiên bản và nêu rõ giới hạn tái lập. Đây là nền tảng để kiểm toán, điều tra sự cố, nghiệm thu tự động hóa và bàn giao vận hành ERP có trách nhiệm.

