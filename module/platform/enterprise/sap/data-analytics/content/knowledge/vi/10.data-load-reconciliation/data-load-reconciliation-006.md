# Phân biệt bản ghi bị từ chối với bản ghi chưa đến hạn nạp

> **Trọng tâm bài học:** phân loại một dòng chưa xuất hiện ở đích bằng phạm vi nguồn, lịch xử lý và bằng chứng của từng chặng, thay vì gán chung nhãn “chưa nạp”. **Nguyên tắc cốt lõi:** bị lọc, bị kiểm tra dữ liệu từ chối, chưa được đọc và chưa đến lượt là các tình huống khác nhau; tổng tiền khớp không làm mất nghĩa vụ giải thích từng khóa thiếu.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt điều kiện thuộc phạm vi, điều kiện đến lượt, kết quả kiểm tra dữ liệu và trạng thái áp dụng/công bố.
2. Lập bảng chứng cứ theo khóa chứng từ, lượt nạp và lần thực thi để phân loại thiếu dữ liệu có căn cứ.
3. Tính số dòng và số tiền của từng nhóm nguyên nhân mà không cộng trùng các lần giao nhận.
4. Chọn xử lý phù hợp cho filter sai, dòng lỗi, lượt chưa chạy và trường hợp chưa đủ bằng chứng.
5. Thiết kế retest và cổng công bố đúng biên dữ liệu, đúng phạm vi quyền, tách kiểm chứng fixture khỏi SAP runtime.

## 1. Một dòng không có ở đích chưa nói được nguyên nhân

Người dùng hỏi: “Dòng đảo đã bị từ chối hay đơn giản là chưa đến hạn nạp?” Nếu chỉ nhìn bảng đích, cả hai khả năng đều tạo ra một dòng vắng mặt. Nhưng cách xử lý rất khác:

- Dòng bị một quy tắc lọc sai loại ra cần sửa quy tắc và khôi phục đúng phạm vi ảnh hưởng.
- Dòng vi phạm hợp đồng dữ liệu cần xác định lỗi ở nguồn, mapping hoặc cấu hình kiểm tra; không chỉ đợi lịch kế tiếp.
- Một lượt chưa được thực hiện cần điều tra lịch, điểm dừng và khả năng tiếp tục; không có cơ sở sửa giá trị chứng từ.
- Dòng chưa tới lượt theo lịch đã duyệt có thể chờ, nhưng báo cáo vẫn chưa được nhận là đầy đủ cho một biên lớn hơn phần đã xử lý.
- Dòng đã ghi ở bảng hiện trạng nhưng chưa vào phiên công bố cần kiểm đường tiêu thụ, không nạp lại vô điều kiện.

Một nhãn duy nhất `PENDING` không đủ để quyết định. Nó thường gộp cả sự chờ hợp lệ, lỗi đã biết và điều chưa biết.

### 1.1. Bốn câu hỏi độc lập

| Câu hỏi | Bằng chứng cần có | Không thể suy từ |
|---|---|---|
| Dòng có thuộc hợp đồng đối soát không? | Biên nguồn, bộ lọc nghiệp vụ, hạt, trạng thái và đơn vị | Nó có hoặc không có trong preview |
| Dòng đã đến lượt theo chính sách chưa? | Lịch hoặc điều kiện kích hoạt, múi giờ, thời điểm quan sát | Chỉ ngày hạch toán của chứng từ |
| Dòng đã qua chặng nào? | Lượt/lần thực thi, raw hoặc chứng cứ đọc, kết quả biến đổi và ghi | Màu xanh của flow tổng |
| Dòng có trong phiên người dùng đang đọc không? | Manifest phiên đích, mô hình, bộ lọc và danh tính | Thời gian refresh giao diện |

Bốn câu hỏi không thay thế nhau. Ví dụ, một dòng thuộc tháng 6 có thể chưa đến lượt một batch đọc theo lịch, nhưng lại đã thuộc chuẩn nguồn cần cho báo cáo chốt 18:00. Khi đó có thể hợp lệ về lịch thu nhận mà chưa đủ điều kiện phát hành báo cáo 18:00.

### 1.2. Phân loại chẩn đoán, không bịa trạng thái SAP

Các tên trong bảng sau là **mã logic của hồ sơ học tập**, không phải danh sách trạng thái chuẩn chung cho SAP Datasphere, BW/4HANA hay mọi connector. Khi triển khai, giữ nguyên trạng thái gốc của sản phẩm và ánh xạ có tài liệu sang kết luận đối soát.

| Kết luận logic | Khi nào được dùng | Hướng xử lý |
|---|---|---|
| `OUT_OF_CONTRACT` | Chứng minh dòng nằm ngoài phạm vi đã duyệt | Không ghi là thiếu; lưu lý do và chuẩn phạm vi |
| `NOT_YET_ELIGIBLE` | Chứng minh điều kiện bắt đầu chưa tới tại thời điểm quan sát | Chờ có kiểm soát; không nhận đã đủ một biên chưa xử lý |
| `EXPECTED_NOT_READ` | Dòng thuộc chuẩn cần đối soát, có bằng chứng lượt tương ứng chưa đọc | Xử lý phần chưa thực hiện; kiểm lịch và điểm tiếp tục |
| `FILTERED_BY_RULE` | Có chứng cứ dòng vào chặng biến đổi rồi bị rule loại | Xác minh rule đúng hay sai với hợp đồng nghiệp vụ |
| `REJECTED_BY_VALIDATION` | Có kết quả kiểm tra gắn với dòng/lượt và lý do cụ thể | Sửa nguyên nhân, xử lý lại theo đường được hỗ trợ |
| `WAITING_IN_PIPELINE` | Có bằng chứng đang chờ ở một chặng xác định | Theo dõi chặng đó, tuổi chờ và điều kiện chuyển tiếp |
| `APPLIED_NOT_PUBLISHED` | Dòng đã được xác nhận ghi bền vững nhưng chưa thuộc phiên công bố | Kiểm cổng phát hành và đường tiêu thụ |
| `PRESENT_IN_PUBLICATION` | Khóa và field đúng trong phiên/danh tính đang đối soát | Kiểm tiếp replay, phạm vi và chất lượng toàn bộ tập |
| `UNKNOWN` | Bằng chứng chưa cho phép chọn một nguyên nhân | Giữ phần chưa biết, thu thập thêm; không tự điền 0 |

Có thể giữ nhiều cột như `RootCause`, `ProcessingStage`, `DeadlineState`, `PublicationState`. Chỉ khi lập bảng số kiểm soát mới chọn một **nhóm phân loại chính không chồng lấn** cho từng khóa tại cùng thời điểm. Không cộng “bị lọc” và “chưa công bố” như hai dòng thiếu nếu đó vẫn là một chứng từ.

## 2. Viết hợp đồng chứng cứ trước khi gắn nhãn

### 2.1. Đơn vị phân loại là khóa trong một ngữ cảnh

Một dòng không có trạng thái cố định suốt đời. Cùng khóa có thể bị filter ở attempt cũ, đã xử lý thành công ở attempt sửa và tiếp tục được giao lại lần nữa. Hãy định danh ít nhất:

```text
Hồ sơ đối soát:
  ContractVersion + SourceEvidenceId + TargetPublicationId + ObservedAt

Dòng nghiệp vụ:
  SourceSystem + CompanyCode + FiscalYear + DocumentNumber + LineNumber

Bằng chứng thực thi:
  LogicalBatchId + AttemptId + NativeRunOrRequestId + ObjectId

Kết quả:
  SourceMembership / ReadEvidence / RuleOutcome / DurableApplyEvidence
  PublicationMembership / ReasonCode / DeadlineEvidence / EvidenceReference
```

Các trường trên là thiết kế hồ sơ, không khẳng định mọi sản phẩm SAP đều cấp đủ cột cùng tên. Với một tuyến thực, phải ghi cột nào do công cụ cung cấp, cột nào do lớp quản trị bổ sung và cột nào chưa thu được.

Khóa của DT-06 gồm hệ S1, công ty, năm tài chính 2026, số chứng từ và dòng. Sổ 0L là ngữ cảnh cố định của tình huống. Nếu mở rộng sang nhiều sổ, phải đánh giá lại hạt/khóa và hợp đồng; không mặc nhiên giữ nguyên khóa cũ.

### 2.2. Hồ sơ điều kiện đến lượt

Để kết luận “chưa đến hạn”, phải trả lời được:

1. Đến hạn **đọc**, **áp dụng**, hay **công bố**?
2. Dựa trên lịch cố định, sự kiện nguồn, trạng thái phê duyệt hay một điều kiện nghiệp vụ?
3. Dùng múi giờ nào? Biên bằng đúng thời điểm có được nhận chưa?
4. Dòng đã thuộc biên nguồn mà báo cáo đang yêu cầu hay chưa?
5. Thời gian chờ được phê duyệt là bao nhiêu và ai chịu trách nhiệm?
6. Bằng chứng lịch có còn hiệu lực ở attempt đang xét không?

Không dùng `LoadTime` làm thời gian thay đổi nguồn. Không tự xem `PostingTime` là con trỏ delta. Thời điểm nghiệp vụ, vị trí thay đổi nguồn, giờ job và giờ công bố có vai trò khác nhau.

Trong DT-06, các khoảng L1–L3 là nhật ký thử đã được giao. Tình huống **không cung cấp SLA số giây/phút hoặc lịch scheduler thật**. Vì vậy, tại mốc đối soát 18:00 có thể khẳng định ba khóa cần có còn thiếu và L3 đã bị bỏ qua; chưa được tự kết luận một SLA vận hành cụ thể đã vi phạm bao nhiêu phút.

### 2.3. Luồng ra quyết định

```mermaid
flowchart TD
    A["Khóa vắng trong phiên đang đọc"] --> B["Chốt contract, biên và danh tính"]
    B --> C{"Thuộc chuẩn nguồn cần đối soát?"}
    C -->|"Không, có bằng chứng"| D["Ngoài hợp đồng; lưu lý do"]
    C -->|"Chưa biết"| E["UNKNOWN; chưa ký đầy đủ"]
    C -->|"Có"| F{"Có chứng cứ đã áp dụng?"}
    F -->|"Có"| G["Kiểm phiên công bố, filter và quyền"]
    F -->|"Không hoặc chưa rõ"| H{"Có kết quả loại hoặc lỗi theo khóa?"}
    H -->|"Có"| I["Phân biệt filter với validation; nối attempt"]
    H -->|"Không"| J{"Có bằng chứng chưa đến lượt?"}
    J -->|"Có"| K["Chờ có kiểm soát; chưa tuyên bố đủ biên"]
    J -->|"Không"| L["Kiểm lượt chưa chạy, hàng đợi hoặc mất dấu"]
    I --> M["Sửa nguyên nhân và retest đúng phạm vi"]
    L --> M
    G --> M
    M --> N["Đối chiếu khóa, field, dấu và công ty"]
    N --> O["Chỉ công bố sau các cổng liên quan"]
```

Một bước trả `UNKNOWN` là kết quả có ích nếu nó ngăn sửa sai chỗ. Nhưng khi đã có chứng cứ L2 loại âm, không tiếp tục dùng `UNKNOWN` để che lỗi đã xác định.

## 3. Ví dụ hoàn chỉnh: DT-06 có hai loại thiếu dữ liệu khác nhau

### 3.1. Chuẩn nguồn và câu hỏi nghiệp vụ

Đơn vị: **triệu VND**. Kỳ 06/2026, sổ 0L, múi giờ Việt Nam. Tất cả bốn dòng đã ghi sổ; không có thuế và không có chuyển đổi tỷ giá. Số âm của bản đảo đã nằm trong số tiền.

Chỉ tiêu là tổng có dấu của các dòng doanh thu theo ngày hạch toán. Khi cộng cả dòng gốc và dòng đảo, không lọc bỏ riêng hóa đơn gốc để “xử lý hủy”. Tên INV-A/INV-B là tham chiếu của fixture, không phải mã loại chứng từ SAP.

| Khóa ngắn | Khóa đầy đủ | Giờ ghi sổ ngày 30/06 | Tham chiếu | Giá trị | Lượt dự kiến |
|---|---|---|---|---:|---|
| K1 | S1/A/2026/61001/10 | 16:20 | INV-A | +120 | L1 |
| K2 | S1/A/2026/61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| K3 | S1/B/2026/62001/10 | 17:40 | INV-B | +75 | L3 |
| K4 | S1/B/2026/62002/10 | 17:50 | INV-B2 | +45 | L3 |

Nhật ký thử:

- L1 đọc đến hết 17:00.
- L2 đọc sau 17:00 đến hết 17:30; rule loại dấu âm làm mất K2.
- L3 dự kiến đọc sau 17:30 đến hết 18:00; bị bỏ qua khi tác vụ dừng.
- Chuẩn đối soát được chốt tại 18:00. Trước sửa, đích chỉ có K1.

Các khoảng giờ này mô tả ca thử. Muốn hiện thực trên SAP phải dùng cơ chế delta và vị trí tiếp tục được tuyến nguồn hỗ trợ, không thay bằng bộ lọc giờ tự suy ra.

### 3.2. Bảng chứng cứ trước sửa

Bảng sau là hồ sơ **giả lập** từ dữ kiện đã cho, không phải log đã truy xuất trên SAP thật. `NOT_RUN` không có nghĩa một run thật đã đọc được 0 dòng.

| Lượt/attempt logic | Chuẩn kỳ vọng | Bằng chứng đọc | Kết quả rule | Bằng chứng áp dụng | Kết luận |
|---|---|---|---|---|---|
| L1-A1 | K1, +120 | Đã đọc K1 | Giữ K1 | K1 đã có ở đích | Phần L1 đã được tái hiện |
| L2-A1 | K2, −120 | Đã đọc K2 | Rule `Amount >= 0` loại K2 | K2 vắng | `FILTERED_BY_RULE`, rule sai với contract |
| L3, chưa có attempt chạy | K3/K4, +120 | Lượt bị bỏ qua; không có kết quả đọc | Chưa đánh giá | K3/K4 vắng | `EXPECTED_NOT_READ` cho chuẩn 18:00 |

Không đổi cột “bằng chứng đọc” của L3 thành `read_count=0` như một kết quả đo. Có thể ghi riêng `ObservedReadCount = NULL`, `AttemptState = NOT_RUN` và `ExpectedKeyCount = 2`. Đây là ba thông tin khác nhau.

Nếu hệ thống thật chỉ cho thấy K2 vắng mà không có raw hoặc log filter, chưa được gán chắc `FILTERED_BY_RULE`. Trong fixture, nguyên nhân này đã được cung cấp. Trong triển khai, phải thu bằng chứng tương ứng.

### 3.3. Vì sao không được gọi cả ba dòng là “bị từ chối”?

K2 bị loại bởi quy tắc nghiệp vụ được cài sai. K2 không phải một khoản tiền vô hiệu: nó là bản đảo hợp lệ cần giữ nguyên −120. Chưa có dữ kiện rằng một engine kiểm tra kỹ thuật đã đưa K2 vào error stack.

K3 và K4 chưa đi qua lượt L3. Chúng chưa nhận một kết quả validation nào trong lượt bị bỏ qua. Một báo cáo lỗi trống không chứng minh chúng hợp lệ hay đã vào đích; chỉ chứng minh báo cáo đó không chứa lỗi mà nó đang liệt kê.

Tại 18:00, gọi K3/K4 “chưa đến hạn” để bỏ qua kiểm soát là sai: chuẩn đang yêu cầu đủ bốn khóa đến 18:00. Kết luận đúng là **phần cần cho chuẩn này chưa được thực hiện**. Nếu muốn đánh giá có vi phạm thời hạn vận hành hay không, cần bổ sung lịch/SLA có thẩm quyền, không tự bịa một ngưỡng.

### 3.4. Số kiểm soát theo nguyên nhân

Với **bốn khóa nguồn duy nhất** của cùng chuẩn 18:00, các nhóm chính không chồng lấn là:

```text
4 khóa kỳ vọng
  = 1 khóa đã áp dụng
  + 1 khóa bị filter sai
  + 2 khóa thuộc lượt chưa đọc

Giá trị nguồn = 120 + (-120) + (75 + 45) = 120
Giá trị đích trước sửa = 120
Đích - nguồn toàn bộ = 0
```

Đẳng thức tiền của từng nhóm chỉ dùng được vì fixture có giá trị nguồn đầy đủ. Nếu amount của dòng lỗi bị thiếu ở nguồn hoặc chưa xác định, không tự thay bằng 0 để vẫn có một phép cộng đẹp.

| Phạm vi | Khóa nguồn | Nguồn | Đích trước sửa | Đích − nguồn | Chứng cứ thiếu |
|---|---:|---:|---:|---:|---|
| A | 2 | 0 | 120 | +120 | K2 bị filter |
| B | 2 | 120 | 0 | −120 | K3/K4 chưa được đọc trong L3 |
| Tổng | 4 | 120 | 120 | 0 | Ba khóa thiếu, hai nguyên nhân |

Nguồn có dương 240 và âm −120. Đích trước sửa có dương 120, âm 0. Tổng ròng khớp không chứng minh đã đủ dòng, đã nhận bản đảo hay đã lấy doanh thu B.

Bảng này cũng chỉ ra vì sao không cộng sai lệch tuyệt đối theo công ty rồi gọi 240 là “doanh thu thiếu”. 240 là tổng độ lớn sai lệch công ty trong phép đo ấy; số ròng thiếu và tập chứng từ thiếu là những khái niệm khác.

### 3.5. Sửa theo từng nguyên nhân, không đợi mù

**Nhánh K2:** người phụ trách nghiệp vụ xác nhận chỉ tiêu phải giữ bản đảo. Nhóm phát triển sửa rule loại âm và xác minh đường khôi phục L2 theo cơ chế được hỗ trợ. Giữ log L2-A1 và tạo attempt sửa có liên kết; không đổi lịch sử L2-A1 thành đã nhận K2.

**Nhánh K3/K4:** nhóm vận hành xác minh vì sao L3 bị bỏ qua, trạng thái nguồn và điểm tiếp tục còn dùng được. Khôi phục phần L3 cần thiết sau khi bảo đảm không làm nhân K1/K2 hoặc bỏ lịch sử khác. Không sửa tiền của hai chứng từ B.

| Trạng thái đích | Khóa | A | B | Tổng ròng | Được công bố là đủ chuẩn 18:00? |
|---|---:|---:|---:|---:|---|
| Trước sửa | K1 | 120 | 0 | 120 | Không |
| Mới khôi phục K2 | K1/K2 | 0 | 0 | 0 | Không; L3 còn thiếu |
| Khôi phục đủ L2/L3 | K1/K2/K3/K4 | 0 | 120 | 120 | Chỉ sau kiểm khóa, field, quyền và bằng chứng biên |
| Chạy lại cùng phạm vi đúng | Vẫn bốn khóa | 0 | 120 | 120 | Kết quả không đổi; giữ log attempt mới |

Nạp bù đúng ba dòng thiếu. Sau sửa: bốn dòng/bốn khóa, dương 240, âm −120, ròng 120. Nếu có bản ghi giao lại trong raw, phân biệt số bản tin raw với số dòng hiện trạng được báo cáo.

### 3.6. Bốn quyết định thiết kế và lý do

1. **Giữ riêng lý do thiếu và trạng thái thời hạn.** L3 chưa đọc là điều đã biết; số phút vi phạm SLA chưa được cung cấp. Ghép hai điều vào một nhãn sẽ tạo kết luận vượt bằng chứng.
2. **Phân loại theo khóa, biên và attempt.** K2 có thể thất bại ở attempt cũ nhưng đúng ở attempt sửa. Chỉ lấy trạng thái gần nhất theo tên mã mà không xét lineage có thể chọn sai phạm vi.
3. **Dùng net, dấu, công ty và từng khóa.** Hai lỗi của DT-06 bù trừ ở tổng; không một số net riêng lẻ nào chứng nhận đủ bốn chứng từ.
4. **Tách xử lý lỗi khỏi công bố.** Một bản sửa L2 hợp lệ tạo net0 tạm thời. Cho công bố ngay sẽ thay một báo cáo chưa đủ bằng báo cáo khác cũng chưa đủ.

### 3.7. Phiếu nghiệm thu đầu-cuối đã điền

Mã hồ sơ logic `DT06-DISPOSITION-C18`; chuẩn nguồn là bốn dòng trong mục 3.1, phiên đích trước sửa chỉ K1. Quan sát dưới đây là giả lập để minh họa cách quyết định, không phải bằng chứng SAP runtime.

| Cổng | Given — điều kiện | When — thao tác | Then — kết quả bắt buộc và quan sát mẫu |
|---|---|---|---|
| G1 — chuẩn | Contract 06/2026/0L, VND triệu, mốc18:00 | Lập tập nguồn chuẩn | Bốn khóa, A0/B120, dương240/âm−120; PASS phép tính fixture |
| G2 — nguyên nhân | Đích chỉ K1; log L2 loại âm, L3 bị bỏ qua | Nối từng khóa với evidence | K2 filter sai; K3/K4 chưa đọc; không gán cả ba vào error stack |
| G3 — retest L2 | Sửa rule theo quyết định được duyệt | Khôi phục K2 đúng một lần | Hai khóa/net0, K1=120/K2=−120; PASS sửa L2, HOLD công bố C18 |
| G4 — retest L3 | L2 đã đủ, phần L3 còn đọc lại được theo tuyến | Nạp K3/K4 và kiểm durable state | Bốn khóa, K3=75/K4=45, A0/B120; không có khoản tiền bù giả |
| G5 — replay | Trạng thái chuẩn đã được xác nhận | Giao lại cùng phạm vi theo semantics hiện trạng | Vẫn bốn dòng/bốn khóa, dương240/âm−120/net120; không nhân dòng khi nối gốc–đảo |
| G6 — quyền | Phiên chuẩn và các danh tính kiểm thử | Mở, truy ngược, lọc và export | U-A chỉ hai A/net0; U-B chỉ hai B/net120; U-AB bốn/net120; U-0 không chi tiết/tổng |
| G7 — phát hành | Có evidence biên, lineage và các cổng đạt | Đề nghị công bố lại | Nghiệp vụ ký số công ty; phát triển ký khóa/rule; phân tích giữ đối soát/quyền; vận hành giữ điểm dừng, chạy bù và kiểm lịch kế tiếp |

**Ngoại lệ giữa G3 và G4:** nếu L3 dừng sau khi K3 đã commit nhưng trước K4, hiện trạng là K1/K2/K3, net75. Không kết luận “toàn L3 đã lỗi nên chưa ghi gì”. Xác minh phần đã áp dụng bền vững rồi tiếp tục theo thủ tục phù hợp. Retest phải về bốn khóa/net120; append lại K3 và thêm K4 sẽ tạo năm dòng/net195, phải FAIL.

Nếu không còn chuỗi thay đổi đủ để phục hồi, giữ sự cố và đánh giá baseline mới có kiểm soát cùng điểm nối được hỗ trợ. Không đánh dấu các khóa mất dấu là “chưa đến hạn” hoặc sửa checkpoint để làm xanh monitor.

## 4. Phân biệt bằng chứng kỹ thuật trong từng sản phẩm SAP

### 4.1. BW/4HANA: error handling là cấu hình, không phải suy đoán

DTP có cơ chế xử lý dòng lỗi. Khi được bật theo cấu hình phù hợp, các dòng lỗi có thể được giữ trong DTIS và xử lý qua error DTP. Kiểm tra lỗi có thể nằm ở biến đổi hoặc cập nhật đích. Đây là khả năng của DTP được tài liệu hóa, không chứng minh mọi dòng vắng trong báo cáo đều có trong DTIS [1].

Hồ sơ cần nối DTP/request/lần chạy với bước gây lỗi, khóa và kết quả đích. Nếu việc loại dòng xảy ra ở một filter hợp lệ về kỹ thuật, không mặc nhiên có bản lỗi. Với K2 của DT-06, bằng chứng được giao là **filter âm sai**, không phải “BW đã xác nhận chứng từ hỏng”.

Các lựa chọn error handling có thể khác nhau về dừng cập nhật, giữ dòng lỗi và cho cập nhật phần hợp lệ. Vì vậy màu request phải được đọc cùng cấu hình: một lựa chọn cho request xanh có thể vẫn để lại dòng lỗi cần xử lý [2]. Hợp đồng đầy đủ của báo cáo phải được kiểm riêng, không tự nhận green là đủ chuẩn nguồn.

DTP Monitor cho phép đi từ request tới thông tin xử lý và các dấu vết liên quan; khi sửa một request, có thể có run ID mới [3]. Giữ quan hệ giữa lần lỗi và lần sửa thay vì ghi đè kết quả cũ.

Không hướng dẫn người học tự sửa số doanh thu trong vùng lỗi để đạt net120. Phải xác định dữ kiện có thẩm quyền và nguyên nhân mapping/rule; mọi thao tác xử lý lại trên hệ thống thật cần đúng quyền và thủ tục được duyệt. Hỗ trợ còn phụ thuộc release và runtime của transformation/DTP, không lấy mô tả của một phiên bản làm bảo đảm cho mọi hệ.

### 4.2. Datasphere: đọc tới object/run, không chỉ flow tổng

Monitoring Flows có thông tin lần chạy và phần chi tiết để điều tra lỗi [4]. Hãy giữ định danh flow/object/run, thời điểm quan sát, phần đọc được của log và bằng chứng đích. Không chỉ chụp một dòng “last run”.

Các trạng thái object như Created, Failed hoặc Retrying mô tả công việc của đối tượng; Retrying còn có thể liên quan chờ delta từ nguồn theo tài liệu [5]. Chúng không tự xác định khóa nào bị validation từ chối. Khi chỉ có lỗi ở mức object, ghi phạm vi object bị ảnh hưởng và điều chưa biết về từng dòng.

Run settings phân biệt chạy delta theo interval với At Scheduled Time. Chế độ được hỗ trợ phải kiểm theo tuyến và cấu hình thực [6]. Do đó:

- Không dùng giả định “Initial and Delta luôn chạy mãi” để kết luận flow đã dừng bất thường.
- Không thấy một run đang Active không có nghĩa một dòng cụ thể đã đến hạn hoặc đã tới đích.
- `Scheduled Next Run` là bằng chứng lịch hữu ích, nhưng không chứng minh khóa đó chắc chắn sẽ được đọc nếu filter hoặc continuity sai.
- Một object hoàn tất truyền dữ liệu theo monitor vẫn cần đối soát định nghĩa nghiệp vụ và phiên công bố mà dự án yêu cầu.

Các lựa chọn pause/resume/stop/restart có hệ quả khác nhau [7]. Bài này không yêu cầu bấm chúng. Trước bất kỳ phục hồi thật nào, người phụ trách phải kiểm đúng kiểu nguồn, load/run settings, dữ liệu đã áp dụng và khả năng giữ/đọc lại thay đổi.

### 4.3. Đường tiêu thụ và quyền

Dữ liệu đã vào tầng thu nhận chưa chắc được phép hiện cho mọi người. DAC bảo vệ dữ liệu theo đối tượng và tiêu chí cấu hình; cần thiết kế và kiểm đúng đường consumption [8]. Không coi quyền của người tích hợp là quyền của U-A/U-B.

Data preview có phạm vi và khả năng mô phỏng riêng theo đối tượng/quyền [9]. `View as User` chỉ mô phỏng DAC đã triển khai trong space hiện tại ở các editor được hỗ trợ; view được chia sẻ từ space khác không hỗ trợ phép thử này, còn nguồn chia sẻ liên space có thể cho kết quả không hoàn toàn giống người được mô phỏng. Vì vậy một preview của người làm mô hình không thay được thử ứng dụng hoặc export của người dùng cuối. Nếu U-B không thấy dòng, kiểm cả biên dữ liệu lẫn quyền trên đường đọc đó; nếu U-0 gặp lỗi kết nối, giữ ca quyền ở BLOCKED thay vì nhận là từ chối truy cập đã đạt.

| Quan sát | Có thể nói | Chưa thể nói |
|---|---|---|
| Không có K2 trong error list đang mở | Danh sách đó không trả K2 với điều kiện hiện tại | K2 chắc chắn chưa tới nguồn hoặc đã hợp lệ |
| Object Failed | Có lỗi ở object/run đã xác định | Mọi dòng của object đều bị từ chối và chưa dòng nào được ghi |
| Đã thấy K3 trong raw | Đã thu được bản tin/chứng cứ raw của K3 | K3 đã được áp dụng hoặc được công bố |
| Đích có K3 nhưng report không có | Hai đường đọc cho kết quả khác, cần căn chỉnh | Nguồn chưa gửi K3 |
| U-0 nhận lỗi không có quyền | Có kết quả từ chối theo cơ chế quyền nếu đã xác minh | Count nguồn hoặc số tiền của U-0 bằng 0 |

## 5. Quy trình điều tra một danh sách khóa thiếu

### Bước 1 — Căn chỉnh chuẩn trước khi đếm

Chốt mốc nguồn, measure, tiền/scale, kỳ, sổ, filter, danh tính và phiên đích. Trong DT-06, chuẩn18:00 và trạng thái L1 không phải hai tập tương đương chỉ vì đều có net120.

Nếu nguồn đã thay đổi sau biên, sử dụng bằng chứng bất biến hoặc khả năng tái hiện được xác minh. Lọc `ChangedAt <= 18:00` trên một bảng hiện trạng hiện tại không tự khôi phục amount và thuộc tính cũ đã bị ghi đè.

### Bước 2 — Lập chênh tập khóa

Tách các tập: thiếu, thừa, khóa trùng vật lý và khóa tồn tại nhưng sai field. Đối chiếu bằng khóa đầy đủ. Không dùng amount làm khóa; hai chứng từ có cùng amount vẫn có thể là hai giao dịch khác nhau.

Với chuẩn DT-06 và đích trước sửa:

```text
Thiếu: K2, K3, K4
Thừa: không có trong fixture
Khóa sai amount trong phần đang có: không có trong fixture
Dòng hiện trạng: 1; khóa phân biệt: 1
```

Kết luận này là đầu vào điều tra, chưa phân loại được nguyên nhân nếu chưa có nhật ký.

### Bước 3 — Tìm bằng chứng gần nguồn nhất rồi đi về đích

Cho mỗi khóa, tìm theo thứ tự phù hợp tuyến: có trong chuẩn nguồn không; nguồn đã biểu diễn thay đổi không; consumer đã đọc gì; quy tắc nào xử lý; đích ghi gì; phiên nào công bố. Một bước thiếu bằng chứng không được tự suy thành “0 dòng”.

Giữ lý do nguyên văn từ hệ thống bên cạnh reason logic của dự án. Không biến một lỗi conversion cụ thể thành một nhóm “SAP chậm” hoặc biến một lượt không chạy thành “dữ liệu không hợp lệ”.

### Bước 4 — Kiểm điều kiện đến lượt và hạn riêng

Ví dụ thử lịch **độc lập**, không thay nhật ký chuẩn của DT-06: chính sách EDU-SCHEDULE-01 cho batch chứa K3/K4 bắt đầu lúc18:05, hạn áp dụng18:10, cùng múi giờ Việt Nam. Các mốc này do ca thử bổ sung, không phải SLA vốn có của DT-06.

| Thời điểm quan sát | Bằng chứng | Kết luận về batch thử | Kết luận về chuẩn nguồn18:00 |
|---|---|---|---|
| 18:02 | Lịch hợp lệ bắt đầu18:05, batch chưa chạy | Chưa đến lượt bắt đầu | Đích chưa đủ chuẩn18:00; không nhận đã hoàn tất |
| 18:07 | Run đang xử lý; chưa có lỗi theo khóa; hạn18:10 | Đang trong cửa sổ xử lý nếu không có chứng cứ khác | Chưa công bố đủ cho tới khi áp dụng/đối soát xong |
| 18:11 | Vẫn chưa có attempt hoặc đã biết lỗi lịch | Đã qua hạn mẫu; phải xử lý sự cố, không gọi chưa đến hạn | Hai khóa còn thiếu |
| 18:11 | Chỉ biết report vắng; log/lịch không đọc được | Chưa đủ bằng chứng phân loại chặng | Không được ký đủ; điều tra tiếp |

Tại 18:07, nếu đã có lỗi validation xác định ở K3 thì phải giữ lỗi đó ngay, không đợi18:10 rồi mới công nhận lỗi. “Còn thời gian” không xóa một nguyên nhân đã biết.

### Bước 5 — Chọn hành động theo nguyên nhân

| Nguyên nhân đã chứng minh | Hành động đúng hướng | Hành động gây rủi ro |
|---|---|---|
| Rule loại bản đảo hợp lệ | Sửa rule được duyệt; chạy lại đúng phạm vi; so khóa/dấu | Đổi −120 thành +120 hoặc loại luôn hóa đơn gốc |
| Mapping làm mất Currency | Sửa mapping từ nguồn có thẩm quyền; kiểm lại payload | Điền tiền đích tùy tiện để qua validation |
| Chưa tới lịch hợp lệ | Chờ tới điều kiện đã cam kết, theo dõi thực thi | Gán mọi khóa thiếu vào error stack |
| Lượt đã bỏ qua | Xác minh khoảng/biên chưa xử lý và khả năng phục hồi | Chỉ nhấn chạy lịch mới rồi giả định lịch sử sẽ tự có |
| Timeout không rõ đã commit | Xác minh durable state; tiếp tục/giao lại theo semantics | Xem timeout như chưa ghi gì rồi append |
| Đã áp dụng, chưa công bố | Kiểm phiên, cache/import, filter, cổng phát hành và quyền | Nạp thêm một bản cùng khóa để report có số |
| Chưa biết | Thu thêm bằng chứng và giữ HOLD phần chưa xác định | Đổi reason tùy ý để đóng sự cố |

**Ca validation độc lập:** vẫn dùng K2 có nguồn hợp lệ −120 VND, nhưng bản payload thử bị mapping bỏ trường Currency. Đây là biến thể lỗi kỹ thuật, không phải nguyên nhân gốc L2 của DT-06. Nếu engine theo tuyến thử có bằng chứng từ chối payload đó, ghi `REJECTED_BY_VALIDATION`. Sau sửa mapping, đọc lại từ nguồn được phép và kiểm K2 giữ −120/VND; không kết luận chứng từ đảo cần sửa nghiệp vụ.

### Bước 6 — Retest không chỉ là lỗi biến mất

Retest phải ghi baseline, version rule/schema, phạm vi phục hồi, điểm dừng/tiếp tục và số quan sát. Với DT-06:

- K2 có đúng một biểu diễn hiện trạng, amount−120, tham chiếu đảo đúng.
- K3/K4 lần lượt75/45 và chỉ thuộc B.
- K1 không bị xóa, đổi dấu hoặc ghi lại thành một khoản tiền khác.
- Bốn khóa, dương240/âm−120/net120; A0/B120.
- Chạy lại cùng phạm vi không đổi khóa, field, số dòng hay số dư.
- Giữ log lỗi và retest liên kết; không sửa nhật ký cũ thành PASS.

### Bước 7 — Phát hành kết luận có phạm vi

Một kết luận mẫu:

> DT06-DISPOSITION-C18 xác định K2 bị rule loại âm sai, K3/K4 thuộc lượt L3 chưa thực hiện. Đã tính và kiểm chứng oracle bốn khóa, A0/B120, dương240/âm−120/net120 trên fixture. Cần bằng chứng run/request, continuity, áp dụng bền vững, query time và thử quyền của tuyến thật trước khi xác nhận công bố lại. Chưa có dữ kiện SLA để định lượng vi phạm thời hạn của ca chuẩn.

Người xử lý không cần gửi toàn bộ raw rộng quyền cho người chỉ có quyền B. Có thể chia sẻ hồ sơ kỹ thuật và tham chiếu bằng chứng theo vai trò; không đưa credential hoặc dữ liệu ngoài quyền vào thông báo lỗi.

## 6. Mẫu kiểm chứng bằng dữ liệu và SQL chỉ đọc

### 6.1. Bảng phân loại phải nêu cơ sở

Ví dụ sau mô phỏng lớp quản trị của dự án. Nó không phải schema bảng chuẩn SAP. Cột `ReadState` được lấy từ bằng chứng lượt, không suy đơn giản từ việc thiếu dòng raw.

| Khóa | Thuộc C18 | ReadState | RuleOutcome | Durable | Nhóm chính |
|---|---|---|---|---|---|
| K1 | Có | READ | KEEP | Có | APPLIED |
| K2 | Có | READ | FILTER_NEGATIVE | Không | FILTERED_BY_RULE |
| K3 | Có | NOT_RUN | NOT_EVALUATED | Không | EXPECTED_NOT_READ |
| K4 | Có | NOT_RUN | NOT_EVALUATED | Không | EXPECTED_NOT_READ |

Nếu L3 mất log và không biết đã thực hiện chưa, thay `ReadState` bằng `UNKNOWN`, không giữ `NOT_RUN` từ phỏng đoán. Khi đó reason của K3/K4 phải giữ phần chưa biết.

### 6.2. Truy vấn tổng hợp trên fixture

Mã SQL minh họa kiểu HANA, chỉ tạo CTE và đọc dữ liệu giả lập. Nó không truy vấn, cập nhật hoặc sửa một hệ thống SAP thật. Khi áp dụng, thay CTE bằng nguồn evidence đã được kiểm chứng, giữ đúng kiểu tiền và khóa.

```sql
WITH source_c18 AS (
    SELECT 'S1' AS SourceSystem, 'A' AS CompanyCode,
           '2026' AS FiscalYear, '61001' AS DocumentNumber,
           '10' AS LineNumber, CAST(120 AS DECIMAL(18,2)) AS Amount
      FROM DUMMY
    UNION ALL
    SELECT 'S1','A','2026','61002','10',CAST(-120 AS DECIMAL(18,2))
      FROM DUMMY
    UNION ALL
    SELECT 'S1','B','2026','62001','10',CAST(75 AS DECIMAL(18,2))
      FROM DUMMY
    UNION ALL
    SELECT 'S1','B','2026','62002','10',CAST(45 AS DECIMAL(18,2))
      FROM DUMMY
), evidence_c18 AS (
    SELECT 'S1' AS SourceSystem, 'A' AS CompanyCode,
           '2026' AS FiscalYear, '61001' AS DocumentNumber,
           '10' AS LineNumber, 'READ' AS ReadState,
           'KEEP' AS RuleOutcome, 'Y' AS Durable
      FROM DUMMY
    UNION ALL
    SELECT 'S1','A','2026','61002','10','READ','FILTER_NEGATIVE','N'
      FROM DUMMY
    UNION ALL
    SELECT 'S1','B','2026','62001','10','NOT_RUN','NOT_EVALUATED','N'
      FROM DUMMY
    UNION ALL
    SELECT 'S1','B','2026','62002','10','NOT_RUN','NOT_EVALUATED','N'
      FROM DUMMY
), compared AS (
    SELECT s.*, e.ReadState, e.RuleOutcome, e.Durable,
           CASE
             WHEN e.Durable = 'Y' THEN 'APPLIED'
             WHEN e.RuleOutcome = 'FILTER_NEGATIVE'
                  AND e.ReadState = 'READ' THEN 'FILTERED_BY_RULE'
             WHEN e.ReadState = 'NOT_RUN' THEN 'EXPECTED_NOT_READ'
             ELSE 'UNKNOWN'
           END AS Disposition
      FROM source_c18 s
      LEFT JOIN evidence_c18 e
        ON s.SourceSystem = e.SourceSystem
       AND s.CompanyCode = e.CompanyCode
       AND s.FiscalYear = e.FiscalYear
       AND s.DocumentNumber = e.DocumentNumber
       AND s.LineNumber = e.LineNumber
)
SELECT CompanyCode,
       COUNT(*) AS ExpectedKeyCount,
       SUM(CASE WHEN Disposition = 'APPLIED' THEN 1 ELSE 0 END)
           AS AppliedKeyCount,
       SUM(CASE WHEN Disposition = 'FILTERED_BY_RULE' THEN 1 ELSE 0 END)
           AS FilteredKeyCount,
       SUM(CASE WHEN Disposition = 'EXPECTED_NOT_READ' THEN 1 ELSE 0 END)
           AS NotReadKeyCount,
       SUM(CASE WHEN Disposition = 'UNKNOWN' THEN 1 ELSE 0 END)
           AS UnknownKeyCount,
       SUM(Amount) AS SourceNet,
       SUM(CASE WHEN Disposition = 'APPLIED' THEN Amount ELSE 0 END)
           AS AppliedNet
  FROM compared
 GROUP BY CompanyCode
 ORDER BY CompanyCode;
```

Kết quả kỳ vọng: A có2 khóa, applied1/filter1/notread0/unknown0, nguồn0/áp dụng120; B có2 khóa, applied0/filter0/notread2/unknown0, nguồn120/áp dụng0. Đây là kiểm chứng trên evidence đầy đủ của fixture, không khẳng định cùng tên status sẽ có trên monitor thật.

Trong triển khai, phải kiểm evidence có duy nhất một dòng cho mỗi khóa trong **phiên đối soát đã chọn** trước khi join. Nếu join ba attempt của một khóa vào một dòng nguồn rồi `COUNT(*)`, chính truy vấn kiểm soát đã nhân dòng.

### 6.3. Giới hạn của phép tổng hợp này

Truy vấn nguồn-left-join không phát hiện mọi khóa thừa ở đích. Cần một phép so hai chiều hoặc full outer join riêng để tìm thiếu/thừa. Cũng cần kiểm field-level vì đúng khóa và net vẫn có thể sai amount của từng chứng từ.

Biến thể độc lập: đích đủ bốn khóa nhưng K3=65, K4=55. A0/B120 và tổng120 đều khớp; delta theo K3 là−10, K4 là+10. Không có dòng “bị từ chối” hay “chưa đến hạn” nào giải thích lỗi này: đó là sai giá trị ở hai khóa đã hiện diện.

Không dùng `SUM(DISTINCT Amount)` để chống trùng chứng từ. Phép đó phân biệt giá trị tiền, không phân biệt khóa nghiệp vụ. Tương tự, không dùng một `MAX(AttemptId)` tùy ý thay việc chọn lineage/biên đã xác minh.

## 7. Bộ ca nghiệm thu độc lập

Trừ khi ghi chuỗi tiếp diễn rõ ràng, mỗi ca bắt đầu lại từ baseline được mô tả. Không cộng số sai lệch của các ca thành một lỗi chung. Các mã T/G là mã kiểm thử của bài, không phải mã lỗi SAP.

| Ca | Đầu vào hoặc quan sát | Kết quả bắt buộc |
|---|---|---|
| T01 | C18 và đích trước sửa chỉ K1 | Thiếu K2/K3/K4; A+120/B−120, tổng delta0 nhưng FAIL đầy đủ |
| T02 | Có log L2 đọc K2 rồi filter âm | Phân loại filter sai; không tự gọi lỗi DTIS |
| T03 | L3 chưa chạy, không có số đọc thực | Giữ NOT_RUN và count đọc chưa đo; không ghi đọc0 như actual |
| T04 | Chỉ sửa L2 và áp dụng K2 | Hai khóa/net0; HOLD phát hành C18 vì L3 còn thiếu |
| T05 | Sau T04, áp dụng đủ K3/K4 | Bốn khóa, A0/B120, dương240/âm−120/net120 |
| T06 | Giao lại cùng phạm vi đã đúng | Hiện trạng vẫn bốn dòng/bốn khóa và từng amount không đổi |
| T07 | L3 timeout sau K3 commit | Ba khóa/net75; xác minh durable state trước tiếp tục |
| T08 | Từ T07 append lại K3 rồi thêm K4 | Năm dòng/bốn khóa, net195; FAIL replay |
| T09 | Biến thể payload K2 thiếu Currency có bằng chứng validation | REJECTED_BY_VALIDATION; nguồn −120 vẫn hợp lệ, không sửa dấu |
| T10 | Sửa mapping của T09 và chạy lại đúng phạm vi | K2−120/VND đúng một bản; giữ evidence lỗi và sửa riêng |
| T11 | Không tìm thấy K2 trong màn hình error có filter hẹp | Chưa loại trừ lỗi hoặc filter; kiểm scope/log, không kết luận chắc |
| T12 | EDU-SCHEDULE-01 tại18:02, bắt đầu18:05 | Chưa đến lượt batch mẫu; đích vẫn chưa đủ C18 |
| T13 | EDU-SCHEDULE-01 tại18:11, chưa có attempt | Qua hạn mẫu18:10, không gọi chưa đến hạn |
| T14 | Chỉ có DT-06, không có SLA thật | Không tự bịa số phút vi phạm; vẫn xác nhận thiếu ba khóa ở C18 |
| T15 | Có raw K3 nhưng chưa rõ đích commit | Chỉ xác nhận đã thấy raw; không nâng completed/published |
| T16 | Đã áp dụng K3/K4, phiên report vẫn cũ | Điều tra publication/consumption; không nạp lại vô điều kiện |
| T17 | Đủ khóa nhưng K3=65/K4=55 | Net/công ty khớp nhưng delta field−10/+10; FAIL giá trị |
| T18 | Sáu dòng do lặp K1/K2, giữ K3/K4 | Net120, A0/B120 nhưng dương360/âm−240; FAIL trùng |
| T19 | U-B trước sửa và U-A sau sửa cùng có thể hiện số0 trên UI | U-B thiếu hai khóa; U-A có hai khóa bù trừ. Không đánh đồng |
| T20 | U-0 bị lỗi mạng khi thử đọc | BLOCKED kiểm quyền, không tính là deny PASS |
| T21 | Join evidence của nhiều attempt làm tăng count | Sửa grain/chọn lineage; không sửa oracle nguồn để khớp |
| T22 | Mất log L3 và không chứng minh có/không chạy | UNKNOWN phần chặng, HOLD đầy đủ; không gán NOT_RUN vô căn cứ |

Ca T09/T10 là một nhánh giả lập khác với nguyên nhân L2 chuẩn. T12/T13 dùng chính sách thời gian bổ sung riêng. Chúng mở rộng phương pháp kiểm chứng mà không đổi bốn chứng từ hoặc giả định của DT-06.

## Lỗi thường gặp và cách sửa

| Cách hiểu hoặc cách làm sai | Hệ quả | Cách sửa |
|---|---|---|
| Mọi dòng vắng đều là rejected | Gửi sai nhóm xử lý, bỏ qua lượt chưa chạy | Nối bằng chứng theo khóa từ nguồn tới công bố |
| L2 loại âm nghĩa chứng từ âm sai | Mất bản đảo hợp lệ, A bị ghi thừa120 | Giữ −120 và sửa rule sai với công thức |
| L3 không có error nên đã hợp lệ | Nhầm không được đánh giá với đã PASS | Kiểm kế hoạch/attempt/đọc; NOT_RUN khác validation PASS |
| Ghi read_count0 cho lượt chưa chạy | Tạo bằng chứng đo giả, che lịch bị bỏ qua | Tách expected count, actual nullable và trạng thái attempt |
| Gọi L3 chưa đến hạn tại chuẩn18:00 mà không có lịch | Dùng lời giải thích không được chứng minh để ký đủ | Kiểm phạm vi C18 và lịch/SLA riêng; ghi phần chưa biết |
| Gộp thời hạn đọc và thời hạn công bố | Batch đúng lịch nhưng report vẫn trễ yêu cầu | Đặt điều kiện, chủ trách nhiệm và múi giờ cho từng mốc |
| Chờ hết SLA mới xử lý lỗi đã biết | Kéo dài lỗi mapping/filter không thể tự hết | Giữ reason đã biết và bắt đầu khắc phục theo quy trình |
| Request xanh nghĩa không còn dòng lỗi | Công bố phần hợp lệ như toàn bộ | Đọc error handling và đối soát chuẩn nguồn riêng |
| Timeout nghĩa chưa ghi gì | Retry append tạo net195 | Xác minh durable state rồi xử lý lại theo semantics |
| Có raw nghĩa có báo cáo | Nâng mốc hoàn tất sớm | So riêng received, applied và publication |
| Chọn attempt mới nhất theo tên mã | Có thể lấy sai scope hoặc run còn dở | Chọn lineage, contract, biên và bằng chứng commit |
| Cộng count raw với count hiện trạng | Tăng giả số chứng từ | Tách bản tin giao nhận, dòng hiện trạng và khóa nghiệp vụ |
| Lấy net120 làm bằng chứng đủ | Che ba khóa thiếu hoặc hai dòng trùng triệt tiêu | So khóa, count, dương/âm, công ty và field |
| Sửa trực tiếp tiền đích để làm khớp | Không còn truy nguyên, lỗi sẽ lặp ở lần sau | Sửa tầng gây lỗi, retest và giữ nguồn có thẩm quyền |
| Dùng tài khoản quản trị ký quyền U-B | Bỏ sót lộ dữ liệu hoặc thiếu quyền thật | Thử đúng danh tính và đường đọc/export |
| Xóa log cũ sau retest | Mất nguyên nhân và lịch sử quyết định | Giữ quan hệ lỗi–sửa–kiểm lại cùng phiên evidence |

## Bài thực hành

Các bài độc lập, trừ chuỗi được nói rõ. Dùng số tiền triệu VND và khóa DT-06 ở mục3. Không có yêu cầu chạy trên SAP thật; mọi quan sát thêm dưới đây là dữ kiện thử.

### Bài 1 — Ba khóa thiếu có cùng nguyên nhân không?

Ở mốc18:00, đích chỉ K1. Có log L2 đọc K2 rồi loại do `Amount >= 0`; L3 bị bỏ qua. Không có SLA scheduler thật.

1. Phân loại K2/K3/K4 và cho biết phần nào có thể gọi validation reject.
2. Tính count khóa, nguồn/đích/delta theo A, B và toàn bộ.
3. Viết một câu kết luận về thời hạn không vượt quá bằng chứng.

### Bài 2 — Chưa chạy khác đọc được0

Hồ sơ X ghi L3 `read_count=0`, `status=COMPLETED`, nhưng không có native attempt; lịch sử vận hành xác nhận L3 chưa chạy. Hồ sơ Y là ca thử EDU-SCHEDULE-01: bắt đầu18:05, hạn áp dụng18:10, quan sát18:02 và sau đó18:11 vẫn chưa có attempt.

1. Sửa cách biểu diễn hồ sơ X mà không tạo actual giả.
2. Phân loại Y tại hai thời điểm.
3. Nếu chuẩn báo cáo yêu cầu đủ C18, ở18:02 có được công bố là đầy đủ chỉ vì batch chưa đến lượt không?

### Bài 3 — Bản đảo bị lỗi payload, không phải lỗi nghiệp vụ

Ca thử riêng có nguồn K2 đúng−120/VND nhưng mapping bỏ trường Currency. Engine đã ghi bằng chứng validation không chấp nhận payload này. K1 đã áp dụng, K3/K4 chưa đọc.

1. Phân loại ba khóa còn thiếu trong ca này và so với DT-06 chuẩn.
2. Đánh giá đề nghị đổi K2 thành+120 để qua rule.
3. Nêu retest sau sửa mapping, gồm điều kiện công bố và giá trị cuối.

### Bài 4 — Đủ count và đúng tổng vẫn sai

Một đích có đủ bốn khóa, K1=120/K2=−120/K3=65/K4=55. Danh tính đang thử U-AB, cùng C18.

1. Tính tổng theo công ty và chênh từng khóa so với chuẩn.
2. Có khóa nào được phép giải thích bằng nhãn “chưa đến hạn” không?
3. Viết tiêu chí nghiệm thu bắt lỗi mà chỉ net/count không bắt được.

### Bài 5 — Tiếp tục sau timeout

Bắt đầu sau khi K1/K2 đã đúng. L3 áp dụng K3=75 rồi timeout trước K4. Một triển khai tiếp tục bằng append lại cả K3 và K4.

1. Tính hiện trạng trước tiếp tục và kết quả sai sau append.
2. Nêu trạng thái đúng cần đạt và bằng chứng phải giữ.
3. Viết một điều kiện Given–When–Then về replay, không khẳng định cơ chế exactly-once toàn hệ thống.

### Bài 6 — Hồ sơ gửi nhóm xử lý và thử quyền

Sau sửa đúng, U-A xem hai A/net0, U-B xem hai B/net120, U-AB xem bốn/net120. Trong ca thử U-0, dịch vụ báo mất kết nối nên chưa xác minh quyền. Một người đề nghị gửi toàn bộ raw cho U-B để chứng minh A đã được sửa và đánh dấu U-0 deny PASS.

1. Chỉ ra hai điều không được chấp nhận trong đề nghị.
2. Viết bản kết luận ngắn có root cause, số trước/sau, quyền và phần runtime còn phải kiểm.
3. Nêu ai xác nhận nghiệp vụ, khóa/rule, đối soát/quyền và vận hành theo DT-06.

## Câu hỏi tự kiểm tra

1. Vì sao “không tìm thấy trong error list” không tương đương “chưa đến hạn”?
2. Khi nào NOT_RUN được dùng thay UNKNOWN, và vì sao không được điền read_count0 tùy ý?
3. Dấu âm của amount có quyết định record mode hoặc thao tác xóa không?
4. Một request xanh có tự chứng minh mọi dòng kỳ vọng đã vào báo cáo không?
5. Vì sao phải giữ DeadlineState riêng với RootCause?
6. Source C18 và đích L1 cùng120: những kiểm soát nào làm lộ lỗi?
7. Bản tin raw giao lại nhiều lần có nhất thiết là chứng từ bị nhân bản ở báo cáo không?
8. Retest L2 đạt nhưng L3 chưa đủ: phần nào PASS, phần nào còn HOLD?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài1.** K2 là filter sai với contract, không mặc định validation reject hay error stack. K3/K4 là phần EXPECTED_NOT_READ của C18 vì L3 bị bỏ qua. Nguồn A2 khóa/net0, B2/net120, tổng4/net120; đích A1/net120, B0/net0, tổng1/net120. Delta đích−nguồn A+120/B−120/tổng0. Thiếu ba khóa; nguồn dương240/âm−120, đích dương120/âm0. Câu phù hợp: “Chưa đủ chuẩn18:00 do L2 filter sai và L3 chưa thực hiện; cần lịch/SLA thực để kết luận số phút vi phạm vận hành.” Không tự thêm hạn18:05 cho ca chuẩn.

**Bài2.** X: giữ ExpectedKeyCount2 nhưng ActualReadCount chưa đo/NULL, trạng thái logic NOT_RUN và không có attempt thực; không giữ COMPLETED như một lần đọc thật. Y18:02 là chưa đến lượt bắt đầu theo chính sách mẫu;18:11 đã qua hạn18:10 mà chưa chạy. Cả hai mốc không tự tạo đủ K3/K4 ở đích. Nếu report phải đủC18,18:02 vẫn chưa đủ và không được ký chỉ vì lịch thu nhận chưa tới; cần điều chỉnh kỳ vọng/công bố bằng quyết định được duyệt, không đổi nghĩa dữ liệu.

**Bài3.** K2 có validation reject được chứng minh trong ca payload riêng; K3/K4 chưa đọc, không phải rejected. Ca chuẩnDT-06 khác: K2 bị filter âm. Đổi−120 thành+120 làm sai nghiệp vụ; nếu sau đó nhận cả B, tổng sẽ là120+120+75+45=360, A240 thay0. Retest đúng sửa mapping từ nguồn có thẩm quyền, K2−120/VND một lần; giữ payload lỗi, mapping version và attempt sửa; khôi phục L3, kiểm bốn khóa/A0/B120/dương240/âm−120/net120, replay và quyền trước công bố. Chưa chạy thực thì chỉ PASS fixture, runtime NOT_TESTED.

**Bài4.** A0/B120/tổng120, count4 đều đúng. DeltaK1=0/K2=0/K3=−10/K4=+10; tổngdelta0. Cả bốn khóa đã có nên nhãn chờ thời gian không giải thích giá trị sai. Given C18 và oracle đúng, When đọc đích cùng biên/quyền, Then từng full key phải có đúng amount, currency và tham chiếu; K3=75/K4=45. Sửa mapping/tầng gây phân bổ sai, retest field và các tổng; không thêm khoản bù để net vẫn120.

**Bài5.** Trước tiếp tục: ba dòng/ba khóa, A0/B75/net75, dương195/âm−120. Append K3/K4 thêm120, thành năm dòng/bốn khóa, A0/B195/net195, dương315/âm−120. Đúng là bốn dòng/bốn khóa, K3=75/K4=45, A0/B120, dương240/âm−120. Giữ attempt timeout, bằng chứng K3 durable, phần K4 thiếu, vị trí tiếp tục/lineage và kết quả retest. GWT: Given K3 đã commit trong lượt bị ngắt, When tiếp tục/giao lại cùng phạm vi theo thủ tục được tuyến hỗ trợ, Then mỗi khóa K1–K4 có đúng một bản hiện trạng, field đúng và replay không đổi kết quả. Điều này chỉ chứng nhận phạm vi đã thử, không suy exactly-once ở mọi chặng.

**Bài6.** Không gửi raw của A cho U-B vốn chỉ có quyền B; dùng tham chiếu/bản tóm tắt được phép và bằng chứng theo vai trò. Mất kết nối làm ca U-0 BLOCKED, không chứng minh deny. Kết luận mẫu: “DT-06/C18: K2 bị filter âm sai; L3 chưa thực hiện. Trước1 khóa/net120 nhưng A120/B0; sau đúng4 khóa/net120, A0/B120, dương240/âm−120. Chỉ ký sau replay, biên và quyền thực đã được xác minh; U-0 đang BLOCKED do kết nối, không nhận deny PASS. Phép tính fixture không thay SAP runtime.” Nghiệp vụ ký công thức/số công ty; phát triển bàn giao khóa/rule bản đảo; phân tích giữ đối soát/thử quyền; vận hành ghi điểm dừng, chạy bù, lịch kế tiếp và thời điểm công bố lại.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Error list có phạm vi, bộ lọc và điều kiện ghi lỗi riêng. Dòng có thể bị filter trước validation, chưa đọc, đã áp dụng nhưng report cũ hoặc mất dấu. Muốn kết luận chưa đến hạn cần bằng chứng điều kiện thời gian tương ứng.
2. Chỉ dùng NOT_RUN khi có bằng chứng lượt chưa thực hiện. Không có log chưa đủ để suy chưa chạy; có thể là lỗi quan sát. Count0 là kết quả đo của một lần đọc, khác một lần đọc chưa tồn tại.
3. Không. Trong DT-06, −120 là dòng đảo có khóa riêng; dấu tiền không biến nó thành tombstone hoặc thao tác xóa kỹ thuật.
4. Không. Cấu hình error handling có thể cho cập nhật phần hợp lệ; trạng thái kỹ thuật cũng không chứng minh đúng filter, khóa, field, quyền hoặc biên công bố.
5. Một lỗi mapping đã biết vẫn là lỗi dù còn trong cửa sổ xử lý; một dòng chưa đến lượt vẫn có thể khiến report chưa đủ. Ghép hai trục dễ che nguyên nhân và làm sai quyết định công bố.
6. Tập khóa thiếuK2/K3/K4, count4 so1, công tyA+120/B−120 và tổng dương/âm khác nhau. Net riêng không bắt được hai sai lệch bù nhau.
7. Không. Raw có thể lưu các lần giao nhận để truy vết; bảng hiện trạng/report phải tuân thủ semantics đã chọn. Phải biết đang đếm bản tin, attempt hay chứng từ.
8. PASS phần sửa rule/khôi phụcL2 nếu K2 đã đúng; HOLD công bố đầy đủC18 vì K3/K4 còn thiếu. Không biến PASS một nhánh thành PASS toàn hồ sơ.

</details>

## Checklist nghiệm thu phân loại bản ghi

- [ ] Chốt contract, nguồn bằng chứng, biên, measure, đơn vị/scale và phiên đích.
- [ ] Chọn đúng hạt/khóa đầy đủ; không dùng amount làm định danh.
- [ ] Tách kế hoạch đọc, lần thực thi, giao nhận, áp dụng bền vững và công bố.
- [ ] Thuộc phạm vi, đến lượt, deadline và nguyên nhân thiếu được giữ riêng.
- [ ] Không điền actual0 cho lượt chưa chạy hoặc chặng chưa quan sát được.
- [ ] Mỗi reason có bằng chứng theo khóa/lượt và liên kết tới trạng thái gốc.
- [ ] Filter sai không bị gọi nhầm validation reject hoặc lỗi nghiệp vụ nguồn.
- [ ] Điều chưa biết giữ UNKNOWN; lỗi đã chứng minh không bị che bằng UNKNOWN.
- [ ] Đọc cấu hình error handling/run settings đúng sản phẩm và release.
- [ ] Các nhóm phân loại chính không chồng lấn trong cùng phiên đối soát.
- [ ] Kiểm thiếu/thừa/trùng và field, không chỉ nguồn-left-join hoặc net.
- [ ] Giữ nguyên bản đảo âm và khóa riêng, không nhân dòng khi nối với bản gốc.
- [ ] Retest L2 riêng không được coi đã đủ L3 hoặc toànC18.
- [ ] Replay và timeout kiểm bằng durable state, khóa và amount, không bằng phỏng đoán.
- [ ] Tách dữ liệu raw nhiều lần giao khỏi số dòng hiện trạng được báo cáo.
- [ ] Đúng danh tính U-A/U-B/U-AB/U-0 trên đường đọc, truy ngược, filter và export.
- [ ] Ca lỗi và retest có baseline/version, quan sát trước/sau và người xác nhận.
- [ ] Chưa đo SLA hoặc chưa chạy runtime thì không điền giả PASS hay số phút vi phạm.
- [ ] Chỉ nâng mốc hoàn tất/công bố sau khi đủ từng lượt và các cổng liên quan.

## Tài liệu tham khảo

Nguồn dưới đây xác minh khả năng sản phẩm; chọn đúng edition, release, connection và runtime trước khi áp dụng. DT-06, mã reason, SQL, ma trận phân loại và EDU-SCHEDULE-01 là dữ liệu/thiết kế học tập, không phải schema, SLA hay workflow mặc định SAP.

1. [SAP Help — Handling Data Records with Errors, SAP BW/4HANA](https://help.sap.com/docs/SAP_BW4HANA/ee8f1a1acc9f46f39b7c79eef625ada2/42fbd598481e1a61e10000000a422035.html?locale=en-US): phạm vi kiểm tra dòng lỗi, DTIS và error DTP; kiểm hỗ trợ runtime theo phiên bản.
2. [SAP Help — Options for Error Handling, SAP BW/4HANA 2021](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?version=2021.00): khác biệt giữa dừng request và xử lý phần hợp lệ; màu request phụ thuộc cấu hình.
3. [SAP Help — Monitoring Data Transfer Process](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/11965da3103249338f519d139ac3a993.html): điều tra request, dấu vết xử lý và lần chạy sửa lỗi.
4. [SAP Help — Monitoring Flows, SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html): lần chạy, chi tiết và thông tin theo dõi tích hợp.
5. [SAP Help — Statuses and Substatuses for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/fafc1e21bff040c386c7d691caa30915.html): phân biệt trạng thái flow/object và các trường hợp chờ/thử lại.
6. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): load type, cách chạy delta và điều kiện hỗ trợ theo tuyến.
7. [SAP Help — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html?locale=en-US): hệ quả khác nhau của thao tác quản lý lần chạy; không dùng thay quy trình phục hồi đã duyệt.
8. [SAP Help — Apply a Data Access Control to a Graphical or SQL View](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/8f79fc80d6134a89a03837a205d340cd.html): gắn DAC, ánh xạ tiêu chí và kiểm soát các dòng người dùng được xem trên đường tiêu thụ.
9. [SAP Help — Viewing Object Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/b338e4aa7e7e494eb68c383720ebfd3a.html): phạm vi preview và mô phỏng người dùng; không thay thử đường tiêu thụ thực tế.
