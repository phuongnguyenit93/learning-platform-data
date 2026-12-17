# Xác định mốc chốt số nguồn trước khi so sánh với đích

> **Trọng tâm bài học:** xác định đúng trạng thái nguồn dùng làm chuẩn trước khi kết luận dữ liệu SAP ở đích thiếu, thừa hay đã khớp. **Nguyên tắc cốt lõi:** cùng kỳ hạch toán và cùng giờ chạy báo cáo chưa đủ; hai phía phải cùng hợp đồng số liệu, phạm vi quyền và biên dữ liệu có bằng chứng, rồi mới đối chiếu tập khóa, số dòng và số tiền.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kỳ nghiệp vụ, thời điểm đọc, biên dữ liệu nguồn, điểm đã áp dụng ở đích và phiên công bố.
2. Viết hợp đồng mốc chốt số đủ để tái hiện một phép đối chiếu từ chứng từ SAP.
3. Tính số chuẩn tại các mốc của DT-06, phát hiện hai tổng bằng nhau nhưng dữ liệu thuộc hai trạng thái khác nhau.
4. Chọn cách giữ bằng chứng nguồn nhất quán phù hợp tuyến trích xuất, không coi timestamp là chức năng truy vấn quá khứ.
5. Đặt cổng chấp nhận, dừng so sánh hoặc chặn công bố khi thiếu bằng chứng về biên, độ đầy đủ và quyền.

## 1. Chốt trạng thái nguồn trước, tính chênh lệch sau

Một nhóm báo cáo có thể nói “đích bằng nguồn” khi cả hai cùng hiển thị 120 triệu đồng. Câu đó còn thiếu nhiều điều kiện: nguồn được đọc ở thời điểm nào, gồm những dòng nào, người đọc có quyền công ty nào, đích đã áp dụng đến đâu, và 120 là tổng có dấu hay tổng đã loại số âm?

Trong luồng S/4HANA → trích xuất → Datasphere hoặc BW/4HANA → SAC, mỗi tầng có thể bắt kịp một trạng thái khác nhau. Bài này tập trung vào **chuẩn nguồn** và cách ghép chuẩn ấy với phiên đích. Đây không phải hướng dẫn đóng kỳ kế toán, tạo bút toán hoặc chỉnh sửa hệ thống SAP thật.

### 1.1. Năm mốc có tên riêng

| Khái niệm | Câu hỏi được trả lời | Không được tự suy ra |
|---|---|---|
| Kỳ nghiệp vụ | Những giao dịch nào thuộc tháng 06/2026? | Đã nhận đủ mọi thay đổi của các giao dịch ấy |
| Biên nguồn được chốt | Trạng thái nguồn nào là chuẩn của phép đối chiếu? | Đích đã áp dụng xong trạng thái đó |
| Thời điểm đọc | Người kiểm tra thực hiện truy vấn lúc nào? | Dữ liệu trả về thuộc đúng mốc lịch sử được yêu cầu |
| Điểm áp dụng ở đích | Thay đổi nào đã được ghi nhận bền vững vào sản phẩm đích? | Tầng báo cáo hoặc bản import SAC đã dùng chúng |
| Phiên công bố | Người dùng đang nhìn thấy tập dữ liệu đã được duyệt nào? | Luôn là trạng thái mới nhất của nguồn |

Ví dụ, truy vấn lúc 18:10 có thể đọc một snapshot đã giữ tại 18:00. Cũng có thể nó đọc trạng thái hiện hành tại 18:10. Hai phép đọc ấy không tương đương chỉ vì đều lọc PostingDate trong tháng 6.

### 1.2. “Chốt nguồn” không có nghĩa là dừng mọi hoạt động nguồn

Mục tiêu là xác định một tập trạng thái có thể kiểm chứng, không nhất thiết khóa hệ thống hoặc yêu cầu người dùng ngừng giao dịch. Tùy khả năng được hỗ trợ, dự án có thể dùng một bản trích xuất bất biến, một cơ chế snapshot nhất quán, một biên thay đổi có thể tái tạo, hoặc một báo cáo nguồn đã có cơ chế chốt số phù hợp.

Nếu chưa có cách xác định trạng thái nguồn, kết quả nên là **chưa đủ điều kiện so sánh**, không phải tự chọn một giờ rồi gọi đó là snapshot. Một cột `ChangedAt`, một tên file chứa `1800` hay ảnh chụp màn hình đồng hồ không tự tạo ra tính nhất quán.

Đóng kỳ kế toán cũng không thay thế bằng chứng này. Một yêu cầu nghiệp vụ về kỳ đã đóng không tự chứng minh rằng đường trích xuất, dữ liệu chủ hoặc bản sao tiêu thụ không còn thay đổi.

## 2. Viết hợp đồng mốc chốt số có thể kiểm chứng

### 2.1. Mốc là một phần của hợp đồng, không phải một trường đơn lẻ

Một phép đối chiếu tối thiểu cần giữ các thành phần sau:

| Thành phần | Giá trị của bài mẫu | Vì sao phải ghi |
|---|---|---|
| Định nghĩa chỉ tiêu | Tổng có dấu của dòng doanh thu theo ngày hạch toán | Tránh đổi từ phát sinh sang số dư hoặc tự loại bản đảo |
| Hệ nguồn | S1, object/query nguồn được phép dùng | Cùng số chứng từ có thể tồn tại ở hệ khác |
| Kỳ và sổ | Tháng 06/2026, sổ 0L | Tránh đối chiếu khác kỳ hoặc khác ledger |
| Hạt và khóa | S1, công ty, năm tài chính 2026, số chứng từ, dòng | Tổng đúng không chứng minh đủ dòng |
| Trạng thái | Các dòng đã ghi sổ theo dữ kiện mẫu | Không thêm chứng từ nháp vào tập chuẩn |
| Tiền và scale | VND, đơn vị trình bày triệu đồng | 120 trong bài là 120 triệu, không phải 120 VND |
| Biên nguồn | Mốc đối chiếu 30/06/2026 18:00 giờ Việt Nam | Xác định trạng thái cần chứng minh |
| Dấu và bản đảo | Dấu âm đã nằm trong số tiền | Không đảo dấu lần nữa hoặc xóa riêng hóa đơn gốc |
| Phạm vi quyền | U-A, U-B, U-AB hoặc U-0 | Chuẩn của từng danh tính không giống nhau |
| Bằng chứng nguồn | Snapshot hoặc tập dòng có định danh và phương pháp thu nhận | Có thể đọc lại cùng phiên, không tính từ nguồn đang đổi |
| Phiên đích | Phiên hiện trạng/báo cáo đang được kiểm | Không cộng raw log giao nhận thành tổng nghiệp vụ |
| Quy tắc so sánh | Khóa, field, count, tổng dương/âm/ròng và công ty | Không ký bằng một tổng ròng duy nhất |

Sổ 0L là điều kiện cố định của fixture. Khóa dòng được dùng đúng như dữ kiện đã giao; nếu bài toán thật mở rộng sang nhiều ledger hoặc nhiều cấp hạt, phải chốt lại khóa theo nguồn, không mặc định khóa fixture đủ cho mọi cấu hình.

Có thể biểu diễn hồ sơ bằng các tên logic sau. Đây là **thiết kế học tập**, không phải metadata hoặc checkpoint SAP chuẩn:

```yaml
ComparisonId: DT06-C18-V1
Metric: SignedRevenueByPostingDate
BusinessPeriod: 2026-06
Ledger: 0L
BusinessZone: Asia/Ho_Chi_Minh
SourceCutLocal: 2026-06-30T18:00:00+07:00
SourceCutUTC: 2026-06-30T11:00:00Z
SourceEvidenceId: DT06-SRC-C18-V1
TargetEvidenceId: DT06-TGT-BEFORE-V1
AmountCurrency: VND
DisplayScale: million
SignRule: use_signed_amount_once
IdentityForComparison: U-AB
SourceEvidenceMethod: controlled_fixture_snapshot
RuntimeSAPValidation: NOT_TESTED
```

`SourceEvidenceId` chỉ có ý nghĩa khi trỏ tới dữ liệu và phương pháp thu nhận thực sự. Không tạo một ID đẹp rồi dùng dữ liệu hiện tại không có liên hệ với ID đó.

### 2.2. Phân biệt thời gian nghiệp vụ và thời gian thay đổi

Lọc PostingDate trong tháng 6 trả lời “giao dịch thuộc kỳ nào”. Nó không trả lời “hệ thống đã biết những giá trị nào lúc 18:00”. Chứng từ có ngày hạch toán tháng 6 vẫn có thể được ghi nhận hoặc bổ sung vào đường dữ liệu muộn hơn.

Tương tự, dùng `ChangedAt <= 18:00` trên bảng chỉ giữ hiện trạng không mặc nhiên khôi phục trạng thái quá khứ. Một dòng đã thay đổi sau mốc có thể bị loại hoàn toàn, trong khi điều cần là phiên bản trước của dòng ấy. Dòng đã xóa hoặc trường đã bị ghi đè càng không thể phục hồi chỉ từ timestamp còn lại. Muốn so quá khứ cần lịch sử, snapshot hoặc khả năng tái tạo đã được chứng minh cho đúng nguồn.

Bốn giờ ghi sổ trong DT-06 là dữ kiện của nhật ký thử để giải thích các lượt L1–L3. **Không chuyển chúng thành khẳng định rằng nguồn SAP thật dùng giờ ghi sổ làm thứ tự commit hoặc cơ chế delta.** Trên tuyến thật, phải xác minh ý nghĩa của biên, thứ tự và dấu vết nguồn–consumer được hỗ trợ.

### 2.3. Quy ước biên thời gian phải rõ ràng

Theo dữ kiện DT-06:

- L1: đến hết 17:00.
- L2: sau 17:00 đến hết 17:30.
- L3: sau 17:30 đến hết 18:00.

Vì vậy, ca biên đúng 17:00 thuộc L1; đúng 17:30 thuộc L2; đúng 18:00 thuộc L3. Không áp dụng đồng thời `>=` ở đầu mọi khoảng và `<=` ở cuối mọi khoảng để rồi nạp trùng dòng tại ranh giới. Các ca biên thêm vào bộ thử phải độc lập với bốn dòng gốc.

Ngày 30/06/2026, 18:00+07:00 và 11:00Z là cùng một thời điểm. Không gắn chữ `Z` vào chuỗi giờ Việt Nam mà không chuyển đổi. Nếu độ chính xác nguồn là mili giây, quy tắc “đến hết 18:00” cũng phải quy định rõ đang xét thời điểm chính xác hay toàn bộ giây/phút đó. Bài mẫu dùng mốc chính xác `18:00:00`; không tự mở rộng sang `18:00:59.999`.

## 3. Ví dụ hoàn chỉnh: cùng tổng 120 nhưng không cùng trạng thái

### 3.1. Bộ chứng từ nguồn tự chứa

Kỳ 06/2026, sổ 0L, hệ thống S1, múi giờ Việt Nam. Tất cả các dòng đã ghi sổ và cùng loại tiền VND; đơn vị của mọi số trong ví dụ là **triệu đồng**. Không có thuế hoặc quy đổi tỷ giá. Số âm đã mang ý nghĩa đảo, không nhân thêm −1.

| Khóa rút gọn | Công ty | Chứng từ/dòng | Giờ ghi sổ 30/06 | Tham chiếu | Giá trị | Lượt dự kiến |
|---|---|---|---|---|---:|---|
| K1 | A | 61001/10 | 16:20 | INV-A | +120 | L1 |
| K2 | A | 61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| K3 | B | 62001/10 | 17:40 | INV-B | +75 | L3 |
| K4 | B | 62002/10 | 17:50 | INV-B2 | +45 | L3 |

K1–K4 chỉ là nhãn ngắn cho bảng học tập. Khóa đầy đủ phải giữ S1, công ty, năm tài chính 2026, số chứng từ và dòng; không dùng tham chiếu INV-A làm khóa thay cho hai chứng từ riêng.

Nguồn kiểm soát của mốc 18:00 trong fixture có đủ bốn dòng này. Không có dòng khác trong phạm vi đã định. Trên hệ thống thật, đây là điều phải chứng minh bằng dữ liệu nguồn và phương pháp chốt, không phải điều suy từ tổng 120.

### 3.2. Ba mốc nguồn cho ba câu hỏi khác nhau

| Mốc chuẩn của fixture | Tập khóa | Số dòng | Tổng dương | Tổng âm | Ròng A | Ròng B | Ròng toàn bộ |
|---|---|---:|---:|---:|---:|---:|---:|
| C17: 17:00 | K1 | 1 | 120 | 0 | 120 | Không có dòng | 120 |
| C1730: 17:30 | K1,K2 | 2 | 120 | −120 | 0 | Không có dòng | 0 |
| C18: 18:00 | K1,K2,K3,K4 | 4 | 240 | −120 | 0 | 120 | 120 |

“Không có dòng” không được biến thành chứng cứ rằng phạm vi đã đủ và doanh thu bằng 0. Nếu giao diện có quy ước trình bày ô trống thành 0, hồ sơ đối soát vẫn phải giữ count và trạng thái dữ liệu để phân biệt.

Hai mốc C17 và C18 cùng ròng 120. Nếu chỉ nhìn tổng, đích còn ở C17 có thể bị nhận nhầm là đã bắt kịp C18. Tập chứng từ và số đúng theo công ty bác bỏ kết luận đó.

### 3.3. Đích trước sửa và chuẩn nguồn C18

L2 đã đọc nhưng loại nhầm K2 vì điều kiện bỏ số âm. L3 bị bỏ qua khi tác vụ dừng. Đích trước sửa chỉ có K1. Giữ nhật ký từng lượt, phiên bản quy tắc và số dòng thực nạp; không chỉ lưu giờ job kết thúc.

| Phạm vi | Dòng nguồn C18 | Giá trị nguồn | Dòng đích trước | Giá trị đích trước | Đích trừ nguồn | Đích sau nạp bù |
|---|---:|---:|---:|---:|---:|---:|
| A | 2 | 0 | 1 | 120 | +120 | 0 |
| B | 2 | 120 | 0 | 0 để tính delta | −120 | 120 |
| Tổng | 4 | 120 | 1 | 120 | 0 | 120 |

Số 0 ở cột đích trước của B chỉ được dùng trong phép tính chênh lệch tổng theo nhóm, kèm count=0. Nó không xóa sự khác biệt giữa **B chưa có dữ liệu** và **A đã có hai dòng bù trừ**.

Đối chiếu khóa cho kết quả:

```text
Nguồn C18:     K1, K2, K3, K4
Đích trước:    K1
Thiếu ở đích: K2, K3, K4
Thừa ở đích:  không có
Khác amount trên khóa chung K1: không có
Kết luận: FAIL độ đầy đủ tại C18 dù delta tổng = 0
```

### 3.4. Sửa L2 rồi mới khôi phục L3

Sửa điều kiện loại số âm và khôi phục phần thiếu theo cơ chế được nguồn hỗ trợ. Không xóa riêng K1 khi đã cộng cả gốc và đảo, không tạo dòng bù tổng và không dùng kết quả được tính tay làm thay đổi dữ liệu nguồn.

| Trạng thái đích | Tập khóa | Count | A | B | Ròng | Được ký là đủ C18? |
|---|---|---:|---:|---:|---:|---|
| Trước sửa | K1 | 1 | 120 | Không có dòng | 120 | Không |
| Sau sửa và nạp bù L2 | K1,K2 | 2 | 0 | Không có dòng | 0 | Không, còn thiếu L3 |
| Sau khôi phục L3 | K1,K2,K3,K4 | 4 | 0 | 120 | 120 | Chỉ khi qua mọi cổng liên quan |
| Chạy lại cùng phạm vi đã phục hồi | Vẫn K1,K2,K3,K4 | 4 | 0 | 120 | 120 | Phải giữ kết quả và field từng khóa |

Sau L2, đích khớp chuẩn C1730 về số và khóa. Điều đó không cho phép gắn nhãn “đã chốt 18:00” vì hợp đồng đang yêu cầu C18. Không lùi chuẩn nguồn về một mốc thuận tiện chỉ để làm báo cáo qua kiểm soát.

### 3.5. Bốn quyết định thiết kế và lý do

1. **Giữ chuẩn C18 bất biến trong cùng phép đối chiếu.** Nếu đọc lại nguồn hiện hành trong lúc phục hồi, số chuẩn có thể thay đổi và làm mất khả năng giải thích lỗi ban đầu. Khi cần mốc mới, tạo comparison và evidence version mới, giữ cầu nối với phiên cũ.
2. **So theo công ty và theo khóa trước khi tin net.** Chênh +120 của A bù −120 của B. Một sai lệch tổng bằng 0 không hề giảm số dòng thiếu từ ba xuống không.
3. **Tách trạng thái chưa nhận, đã nhận nhưng bị loại và đã áp dụng.** K2 cần truy qua quy tắc L2; K3/K4 cần phục hồi L3. Một nhãn “đích chưa đủ” không đủ để chọn cùng một cách sửa cho cả hai nguyên nhân.
4. **Giữ evidence theo quyền, không dùng số của tài khoản rộng quyền làm kỳ vọng cho mọi người.** U-A sau sửa có hai khóa/0; U-B có hai khóa/120. Hai số khác nhau là đúng dưới hai phạm vi khác nhau.

### 3.6. Phiếu bàn giao và cổng nghiệm thu

Bộ bàn giao `DT06-C18-V1` gồm hợp đồng ở mục 2, bốn khóa nguồn, ba chuẩn C17/C1730/C18, đích trước sửa, nhật ký L1–L3, quy tắc trước/sau và kết quả đối chiếu. Các quan sát bên dưới là **giả lập để học cách ra quyết định**, không phải log chứng minh đã chạy SAP.

| Cổng | Given — điều kiện | When — thao tác | Then — kết quả và quyết định mẫu |
|---|---|---|---|
| G1 — hợp đồng | Đúng tháng 6, 0L, VND/triệu, tổng có dấu và U-AB | Xác nhận phạm vi nguồn/đích | Cùng định nghĩa; không dùng số dư hay loại số âm. Thiếu một điều kiện: HOLD so sánh |
| G2 — chuẩn nguồn | Evidence C18 có phương pháp thu nhận và đúng bốn khóa | Đọc count, dấu, nhóm từ cùng evidence | Count 4; dương 240/âm −120/net 120; A0/B120. PASS fixture, chưa tự xác nhận source runtime |
| G3 — hiện trạng lỗi | Đích chỉ K1, chuẩn C18 không đổi | So tổng rồi so khóa/công ty | Net delta 0 nhưng thiếu K2/K3/K4; A+120/B−120. FAIL completeness, chặn công bố C18 |
| G4 — nạp bù L2 | Quy tắc bỏ âm đã sửa; chỉ K2 được khôi phục | Đối chiếu lại cùng C18 | Hai khóa/net 0; A0, thiếu B hai khóa/120. L2 đạt phần thử, toàn C18 vẫn FAIL |
| G5 — phục hồi L3 | K3/K4 được áp dụng theo thủ tục đã duyệt | Đối chiếu cùng C18 | Bốn dòng/bốn khóa; A0/B120; dương 240/âm −120. PASS dữ liệu mẫu, giữ bằng chứng continuity |
| G6 — replay | Đích đã đủ C18 | Chạy lại đúng phần được hỗ trợ | Vẫn bốn khóa và amount 120/−120/75/45; không nhân bản, không đổi source evidence |
| G7 — quyền | Đúng phiên C18, các danh tính đã duyệt | Đọc, drill và export qua các đường cần thử | U-A2/0; U-B2/120; U-AB4/120; U-0 không chi tiết hoặc tổng. Không dùng lỗi mạng thay ca deny |
| G8 — phiên công bố | Các cổng dữ liệu, biên và quyền đã có actual | Gắn nguồn evidence, đích evidence và thời điểm xác nhận | Công bố đúng phiên được ký; không lấy giờ Refresh làm biên nguồn |

**Nhánh ngoại lệ:** nếu chỉ có ảnh tổng nguồn 120 chụp lúc 18:02, không có tập dòng/biên có thể tái hiện, G2 chưa đạt. Không được chữa thiếu evidence bằng cách cho rằng “nguồn chắc chỉ có bốn dòng”. Thu lại chuẩn có phương pháp phù hợp; nếu chỉ giữ được một biên mới, đánh giá biên mới bằng hồ sơ riêng, không giả làm C18.

Người phụ trách nghiệp vụ ký công thức, kỳ và số đúng theo công ty. Nhóm phát triển xác nhận khóa và quy ước bản đảo; nhóm phân tích giữ đối soát và thử quyền; nhóm vận hành giữ trạng thái từng lượt, điểm dừng, cách chạy bù và kiểm lịch kế tiếp. Phiếu chỉ PASS phần fixture nếu mới tính dữ liệu mẫu. Tuyến SAP, run thực, độ mới, tính nhất quán thu nhận và quyền runtime vẫn `NOT_TESTED` cho tới khi có bằng chứng và người xác nhận tương ứng.

### 3.7. Retest giữ nguyên chuẩn nhưng tạo phiên đích mới

Hồ sơ không kết thúc ở việc điền PASS vào bảng cổng. Dùng cùng `DT06-SRC-C18-V1`, người kiểm tra giữ các quan sát dưới đây thành những lượt riêng, nối ca lỗi với ca sau sửa. Đây vẫn là **quan sát giả lập**; tên evidence chỉ định danh sản phẩm học tập, không phải log hoặc checkpoint SAP đã chạy thật.

| Lượt | Đầu vào và thao tác | Quan sát giả lập | Quyết định và bằng chứng cần giữ |
|---|---|---|---|
| G2-bad | Chỉ có ảnh tổng 120 chụp lúc 18:02, không giữ tập dòng/biên | Không chứng minh được chuẩn tại C18 | HOLD khả năng so sánh. Không tự dựng lại bốn dòng từ đáp án rồi gọi đó là source evidence |
| G2-R | Nối G2-bad: giả định bản trích bất biến C18 gốc còn được lưu hợp lệ; xác minh định danh, phương pháp thu nhận, phạm vi và đọc lại cùng bản ấy | Đúng K1–K4, 4 dòng/4 khóa, dương 240/âm −120, A0/B120/net120 | PASS cổng chuẩn của fixture. Nếu bản gốc không còn và lịch sử không đủ, G2 vẫn HOLD; một ảnh hiện hành mới không thể làm retest này đạt |
| G5-bad | Ca độc lập bắt đầu từ nguồn C18 chuẩn; đích ứng viên có đủ K1–K4 nhưng mapping trả K3=85 và K4=35 | Count4, dương240/âm−120, A0/B120/net120 đều khớp; delta K3=+10, K4=−10 | FAIL field dù mọi tổng đang xét đúng. Giữ evidence ứng viên lỗi, mapping version và hai chênh theo khóa; chưa ký C18 |
| G5-R | Nối G5-bad: sửa mapping ở tầng gây sai, tính lại ứng viên từ cùng chuẩn C18 theo thủ tục được duyệt; không bù tiền ở báo cáo | Evidence mới `DT06-TGT-C18-AFTER-R1` có K1=120, K2=−120, K3=75, K4=45; không thiếu/thừa/trùng hoặc field lệch | PASS dữ liệu mẫu sau sửa. Evidence đích trước lỗi vẫn giữ; source evidence không đổi và không bị ghi đè bằng trạng thái mới |
| G6-R | Từ AFTER-R1, giao lại cùng phạm vi và đọc lại bằng U-AB theo bộ thử | Vẫn đúng bốn dòng/bốn khóa, từng amount và A0/B120; source evidence vẫn C18 | PASS replay đã thử, không suy mọi dạng gián đoạn đều phục hồi được. Giữ attempt/run và manifest để phân biệt lần giao lại với phiên số liệu mới |

**Phiếu kết luận đã điền:** `DT06-C18-V1` nối chuẩn nguồn C18 với evidence đích BEFORE và AFTER-R1, ghi ban đầu thiếu K2/K3/K4 dù net120; sau sửa xác nhận đủ bốn khóa cùng field, dấu và công ty, rồi thử replay không đổi kết quả. Người phụ trách dữ liệu chỉ ký **PASS kiểm chứng fixture** sau các cổng liên quan. Hỗ trợ tuyến, nhất quán thu nhận thực, continuity, quyền runtime và phiên SAC vẫn `NOT_TESTED` nếu chưa quan sát thật. Nếu phải đổi sang biên nguồn mới, mở comparison khác; không dùng ID C18 cũ cho tập năm dòng/net130 của ca sau 18:00.

## 4. Tạo bằng chứng nguồn nhất quán trong chuỗi SAP

### 4.1. Chọn phương pháp theo khả năng được hỗ trợ

Không áp một cơ chế cho mọi S/4HANA edition, CDS, API và công cụ đích. Cần xác minh tổ hợp nguồn, release, giao diện, consumer và chế độ. [Ma trận source–target của SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html) là nơi kiểm phạm vi load type; nó không thay phép thử trên object đã chọn.

Các phương án thiết kế sau là lựa chọn phải được thẩm định, không phải tính năng mặc định của mọi connector:

- **Bản trích xuất nguồn bất biến:** giữ tập dòng và manifest sau khi kiểm đủ phân trang, scope và consistency; các phép đếm/tính nhóm đọc lại cùng bản đó.
- **Đọc nhất quán được dịch vụ hỗ trợ:** ghi phương pháp, giới hạn và định danh có thể tái hiện. Không tự khẳng định nhiều request HTTP cùng một phiên trình duyệt là cùng snapshot.
- **Baseline và luồng thay đổi có biên:** giữ baseline, thứ tự/biên và trạng thái đã áp dụng để dựng đúng trạng thái được yêu cầu. Chỉ làm khi khả năng nguồn–consumer và lịch sử đủ được chứng minh.
- **Báo cáo nguồn đã chốt có kiểm soát:** giữ query/version, lựa chọn, người chạy và tập khóa hoặc bằng chứng tương đương được phép. Kiểm tra báo cáo thực sự có cơ chế chốt, không chỉ một tên biến “as of”.

Nếu chỉ biết dữ liệu được đọc trong khoảng 18:00–18:04 mà không có bảo đảm nhất quán, hãy ghi đúng giới hạn đó. Không đổi nó thành “snapshot tại 18:00”. Với yêu cầu phải so tại một điểm cố định, cổng này có thể phải HOLD cho tới khi có phương án khác.

### 4.2. Nhất quán ở database không tự lan qua toàn pipeline

SAP HANA mô tả `READ COMMITTED` là nhất quán ở mức câu lệnh; `REPEATABLE READ` và `SERIALIZABLE` cung cấp snapshot ở mức transaction. Vì vậy, hai câu SELECT riêng không mặc nhiên đọc một trạng thái chỉ vì chúng nằm gần nhau về thời gian. Xem [SET TRANSACTION trong SAP HANA Cloud](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/20fdf9cb75191014b85aaa9dec841291.html).

Điều này **không** cho phép tự đổi isolation của ứng dụng S/4HANA, đọc bảng nghiệp vụ trực tiếp hoặc giữ transaction dài trên production. Phạm vi thực hành chỉ là dữ liệu được cấp quyền; cơ chế nhất quán phải được kiểm ở dịch vụ và đường đọc thực tế. Một snapshot ở một hệ không tự tạo snapshot phân tán cho nhiều nguồn hoặc nhiều lần gọi API.

Bẫy dễ gặp: lấy count lúc 17:00 được1, rồi lấy net lúc 17:30 được0. Ghép thành hồ sơ “count 1/net 0” tạo một tổ hợp không thuộc bất kỳ chuẩn nào trong bảng DT-06. Cách sửa là tính các số kiểm soát từ cùng tập dữ liệu đã chốt hoặc cơ chế nhất quán được chứng minh, không sửa count cho hợp với net.

### 4.3. Initial hoàn tất khác delta bắt kịp

[Tài liệu run settings của SAP Datasphere](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md) phân biệt các load type và cảnh báo rủi ro hở dữ liệu khi ghép một lần Initial Only với một tác vụ Delta Only riêng. Cấu hình Delta Load Run còn phân biệt chạy theo interval với chạy tại lịch. Vì vậy, không suy một trạng thái job chung cho mọi thiết lập.

Hồ sơ đối soát cần trả lời riêng: tập ban đầu thuộc biên nào, các thay đổi tiếp theo đã được nhận tới đâu, phần nào đã áp dụng, và phiên báo cáo đã dùng phần nào. Không tự đặt một watermark mới chỉ từ giờ initial kết thúc. Trong DT-06, việc L1 hoàn tất không chứng minh L2/L3 đã vào đích.

### 4.4. Monitor cung cấp dấu vết, không thay oracle

[SAP Datasphere Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md) mô tả các thông tin chạy và khả năng tải run details cho loại flow liên quan. Ghi đúng run, object, thời điểm và thông tin lỗi cần thiết; giữ log theo quyền. Dùng chúng để nối bằng chứng, không coi một trạng thái tốt là chứng nhận đúng bốn khóa DT-06.

Với tuyến ODP phù hợp, [Operational Data Provisioning — Monitor Queues](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b5670aaaa2364a29935f40b16499972d/79c97b708ece4d0992050964aa25742f.html) mô tả các góc nhìn queue, subscription, request và unit. Nếu dùng giao dịch ODQMON thay cho ứng dụng này, đối chiếu tài liệu và giao diện đúng release, không mặc định mọi màn hình giống nhau. Hồ sơ phải gắn đúng subscriber; không lấy tiến độ của consumer khác làm bằng chứng cho đích đang thử. Không tự chuyển request ID hoặc thông tin monitor thành mốc 18:00 nếu chưa xác minh cách chúng liên hệ với trạng thái nguồn.

### 4.5. SAC có thể thêm một phiên dữ liệu nữa

[SAP Analytics Cloud About the Modeler](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/c319ef34cf3147f489a7fc099f10765e.html) mô tả Data Timeline theo các thay đổi và job của nguồn được chọn. Với đường import, cần nối phiên model/query nhập tới phiên đã được đối soát ở upstream; một lần tải lại story không phải bằng chứng rằng job import đã lấy C18. Với đường live, cũng phải kiểm query và ngữ cảnh thực sự tiêu thụ, không gán một ngữ nghĩa snapshot chưa có.

Quyền nguồn và quyền bản sao cần được kiểm riêng. [Data access controls của SAP Datasphere](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md) là một cơ chế giới hạn dòng theo thiết kế được hỗ trợ; phải xét cả quyền ở space và đường tiêu thụ. Không cấp thêm quyền rộng chỉ để hai tổng của hai danh tính khác nhau bằng nhau.

## 5. Thực hành lập chuẩn và đối chiếu cùng biên

### 5.1. Chuỗi thao tác có kiểm soát

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và phạm vi"] --> B["Xác định danh tính được phép"]
    B --> C["Chọn biên nguồn cần so"]
    C --> D{"Có cách giữ trạng thái nhất quán?"}
    D -->|Không| E["HOLD và ghi giới hạn bằng chứng"]
    D -->|Có| F["Giữ source evidence cùng manifest"]
    F --> G["Tính khóa count và tổng theo dấu"]
    G --> H["Gắn target evidence và điểm áp dụng"]
    H --> I{"Cùng hợp đồng và cùng biên?"}
    I -->|Chưa| E
    I -->|Đúng| J["So từng khóa và từng công ty"]
    J --> K{"Đủ và không sai field?"}
    K -->|Không| L["Chặn công bố và truy nguyên lượt lỗi"]
    L --> M["Sửa và retest với chuẩn được giữ"]
    M --> H
    K -->|Có| N["Thử replay quyền và phiên báo cáo"]
    N --> O["Lưu quyết định có phạm vi"]
```

1. Ghi câu hỏi: “đích tái hiện đủ nguồn C18 của DT-06 hay chưa”, không ghi chung “đối soát tháng 6”.
2. Chốt nguồn object/query được phép, version, measure, khóa, kỳ, dấu, tiền, scale và danh tính.
3. Xác minh cơ chế thu nhận chuẩn nguồn; giữ tập dòng và manifest cho đúng biên hoặc nêu giới hạn.
4. Đọc từ cùng evidence để tính số dòng vật lý, số khóa, tập khóa, dấu, nhóm và amount theo khóa.
5. Ghi riêng run và phiên đích; xác định lớp đang đếm là raw nhận bản tin, staging, hiện trạng hay báo cáo.
6. Chỉ tính delta nghiệm thu khi hai phía đã đủ điều kiện so sánh. Một đích đang lag vẫn có thể được chẩn đoán thiếu so với C18 đã giữ, nhưng không được ký rằng đích đã ở C18.
7. Sửa đúng nguyên nhân, giữ quan sát trước/sau và đối chiếu lại theo chuẩn cũ; nếu đổi chuẩn, mở hồ sơ mới có lý do.
8. Thử quyền và replay, nối tới phiên tiêu thụ rồi mới đề xuất công bố.

### 5.2. SQL minh họa trên evidence học tập đã chốt

Giả sử dự án thử đã có `EDU_SOURCE_SNAPSHOT` và `EDU_TARGET_SNAPSHOT`, không phải bảng chuẩn SAP. Mỗi bảng chứa cột `SnapshotId`, `SourceSystem`, `Ledger`, `CompanyCode`, `FiscalYear`, `AccountingDocument`, `LineItem`, `PostingDate`, `Currency`, `AmountMillionVND`. Các snapshot chỉ chứa trạng thái đã ghi sổ theo contract. Truy vấn chỉ đọc dữ liệu giả lập được phép; không hướng dẫn tạo hoặc sửa bảng S/4HANA.

Đọc số kiểm soát từ **cùng SnapshotId**, không truy vấn lại nguồn hiện hành cho từng con số:

```sql
SELECT
    CompanyCode,
    Currency,
    COUNT(*) AS PhysicalRows,
    SUM(CASE WHEN AmountMillionVND > 0
             THEN AmountMillionVND ELSE 0 END) AS PositiveAmount,
    SUM(CASE WHEN AmountMillionVND < 0
             THEN AmountMillionVND ELSE 0 END) AS NegativeAmount,
    SUM(AmountMillionVND) AS NetAmount
FROM EDU_SOURCE_SNAPSHOT
WHERE SnapshotId = 'DT06-SRC-C18-V1'
  AND SourceSystem = 'S1'
  AND Ledger = '0L'
  AND PostingDate >= DATE'2026-06-01'
  AND PostingDate < DATE'2026-07-01'
  AND Currency = 'VND'
GROUP BY CompanyCode, Currency;
```

Trước khi chấp nhận SUM, kiểm cột tiền và thành phần khóa không-null, mã tiền đúng, khóa duy nhất và scope đầy đủ. `SUM` bỏ qua null không có nghĩa dòng null là hợp lệ. Count khóa khác với count vật lý; kiểm trùng bằng nhóm đủ khóa, không nối chuỗi thiếu dấu phân cách hoặc dùng `SUM(DISTINCT amount)`.

So thiếu khóa ở đích bằng đúng hai snapshot đã chọn:

```sql
SELECT
    s.SourceSystem, s.CompanyCode, s.FiscalYear,
    s.AccountingDocument, s.LineItem
FROM EDU_SOURCE_SNAPSHOT s
WHERE s.SnapshotId = 'DT06-SRC-C18-V1'
  AND NOT EXISTS (
      SELECT 1
      FROM EDU_TARGET_SNAPSHOT t
      WHERE t.SnapshotId = 'DT06-TGT-BEFORE-V1'
        AND t.SourceSystem = s.SourceSystem
        AND t.CompanyCode = s.CompanyCode
        AND t.FiscalYear = s.FiscalYear
        AND t.AccountingDocument = s.AccountingDocument
        AND t.LineItem = s.LineItem
  );
```

Hai snapshot của ví dụ đã được giới hạn cùng tháng 6/0L/VND/status theo contract. Không tái sử dụng truy vấn này cho một snapshot rộng hơn mà bỏ các điều kiện phạm vi cần thiết. Ngoài anti-join trên, cần kiểm chiều thừa, khóa trùng và field khác trên khóa chung. Chỉ có “không thiếu” chưa chứng minh “không thừa hoặc không sai amount”.

### 5.3. Nhãn kết quả cần phân biệt ba tình huống

- **FAIL đối chiếu:** chuẩn C18 có bằng chứng, đích chỉ K1; đã xác định ba khóa thiếu và chênh theo công ty.
- **HOLD khả năng so sánh:** không biết tập nguồn được thu nhận nhất quán tại biên nào; chưa có chuẩn đủ để ký delta nghiệp vụ.
- **PASS có phạm vi:** hai tập evidence cùng contract, đúng biên và đạt bộ kiểm thử đã nêu. Không mở rộng thành cam kết mọi kỳ, mọi nguồn hoặc mọi dạng phục hồi đều đúng.

Giờ quan sát vẫn có giá trị để đo độ mới và truy vết. [CURRENT_UTCTIMESTAMP của SAP HANA](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-utctimestamp-function-datetime?locale=en-us) cung cấp thời gian UTC của hệ thống theo chức năng đó; nó không phải chứng cứ tự động về biên đã áp dụng hoặc mốc commit nguồn. Giữ vai trò thời gian rõ trong manifest thay vì đổi tên mọi timestamp thành `AsOf`.

## 6. Ngoại lệ và bộ kiểm thử độc lập

### 6.1. Nguồn thay đổi sau biên đã chọn

Biến thể sau **độc lập** với bộ chuẩn bốn dòng: sau C18, tại 18:05 xuất hiện thêm một dòng A hợp lệ +10, vẫn thuộc kỳ tháng 6. Nguồn hiện hành lúc 18:10 có năm khóa, A10/B120/net 130. Đích tái hiện đúng C18 vẫn có bốn khóa, A0/B120/net 120.

Lấy 120−130=−10 rồi kết luận mất dòng tại C18 là sai vì đã đổi mốc nguồn. Với hồ sơ C18, dùng source evidence C18 đã giữ và kết quả khớp 120. Nếu nghiệp vụ cần trạng thái mới, chốt biên mới và yêu cầu đích bắt kịp năm khóa; khi ấy +10 phải được giải thích bằng dòng mới. Không thêm +10 vào oracle C18, cũng không loại dòng mới khỏi nguồn hiện hành để giả khớp.

Nếu source evidence C18 đã mất và không có lịch sử đủ dựng lại, phải ghi không thể tái hiện chính xác phép so cũ. Một bộ lọc kỳ tháng 6 hoặc `ChangedAt` không sửa được khoảng trống bằng chứng đó.

### 6.2. Các ca kiểm thử

Mỗi ca dưới đây bắt đầu từ baseline được ghi, không cộng các số sai thành một “tổng sai lệch” chung. Với ca ngoài DT-06, dữ kiện được thêm chỉ phục vụ kiểm thử độc lập, không thay đổi bốn dòng chuẩn.

| Ca | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| T01 | Đọc chuẩn C17 của fixture | Một khóa K1, dương 120/âm 0/net 120; không gọi là C18 |
| T02 | Đọc chuẩn C1730 | K1/K2, hai khóa, dương 120/âm −120/net 0 |
| T03 | Đọc chuẩn C18 | K1–K4, bốn khóa, dương 240/âm −120/net 120, A0/B120 |
| T04 | So đích trước sửa với C18 | Net delta 0 nhưng thiếu ba khóa, A+120/B−120: FAIL |
| T05 | Chỉ sửa và khôi phục L2 | Đích hai khóa/net 0; còn thiếu K3/K4, chưa công bố C18 |
| T06 | Khôi phục đủ L2/L3 cùng chuẩn C18 | Đích bốn khóa và amount từng khóa đúng, không thiếu/thừa |
| T07 | Replay cùng phạm vi sau T06 | Vẫn bốn dòng/bốn khóa, A0/B120 và đúng từng amount |
| T08 | Chỉ có ảnh chụp tổng nguồn 120 lúc 18:02 | Chưa đủ chứng minh tập nguồn C18; HOLD cổng evidence |
| T09 | Ghép count tại C17 với net tại C1730 | Count 1/net 0 bị bác; không phải trạng thái nguồn của fixture |
| T10 | Ca độc lập thêm A+10 sau 18:00 rồi so nguồn hiện hành với đích C18 | Nhận diện khác biên; không ký lỗi −10 tại C18 |
| T11 | Ghi mốc 18:00+07:00 dưới dạng 11:00Z | Cùng instant; giữ nhãn kỳ và vai trò biên |
| T12 | Gắn Z vào 18:00 mà không chuyển | FAIL chuẩn hóa thời gian; không dùng làm cutoff hợp lệ |
| T13 | Ca độc lập có dòng đúng 17:30 và dòng đúng 18:00 | Theo contract lần lượt thuộc L2/L3, không nạp hai lần ở biên |
| T14 | Monitor báo đã nhận L3 nhưng evidence hiện trạng chỉ K1 | Không nâng applied/published chỉ từ received; truy L2/L3 |
| T15 | U-A/U-B/U-AB đọc cùng C18 sau sửa | Lần lượt 2/0, 2/120, 4/120; đúng khóa và không lộ ngoài quyền |
| T16 | U-0 mở chi tiết/tổng/export trong bộ thử đã duyệt | Không được đọc; lỗi tải không được tính là deny PASS |
| T17 | Đích đủ bốn khóa nhưng K3=85, K4=35 | Count và B120 vẫn đúng; FAIL hai field lệch +10/−10 |
| T18 | Source evidence có một amount null hoặc thiếu currency | Chặn chứng nhận đầy đủ, không lấp 0 hoặc tự gán VND |
| T19 | Upstream đã đủ C18 nhưng SAC import vẫn dùng phiên trước | Chưa ký tầng tiêu thụ; nối đúng job/model/phiên rồi retest |
| T20 | Mở lại hồ sơ C18 sau khi đã công bố một biên mới | Vẫn truy được source/target evidence C18 và quyết định cũ; không bị ghi đè |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc dấu hiệu | Cách sửa |
|---|---|---|
| Lấy giờ bấm Run làm biên nguồn | Đọc kéo dài hoặc nhiều request thành trạng thái lai | Ghi phương pháp snapshot/biên được hỗ trợ và evidence thật |
| Chỉ ghi “tháng 6” | Trộn kỳ nghiệp vụ với trạng thái đã biết tại thời điểm so | Tách kỳ khỏi SourceCut, read time và phiên đích |
| Thấy tổng 120 bằng nhau là ký | Bỏ qua A thừa 120/B thiếu 120 | Kiểm count, khóa, field và công ty |
| Lùi chuẩn về 17:30 sau khi mới sửa L2 | Phát hành net 0 dưới nhãn 18:00 | Giữ chuẩn C18, ghi L3 còn thiếu và chặn công bố |
| Đọc lại nguồn hiện hành mỗi lần retest | Không biết delta do sửa tải hay do nguồn mới | Giữ chuẩn cũ; đổi biên bằng hồ sơ mới và bridge |
| Dùng timestamp hiện trạng để truy lịch sử | Mất phiên cũ hoặc dòng đã xóa | Dùng lịch sử/snapshot đủ hoặc ghi không thể tái hiện |
| Ghép COUNT/SUM từ các lần đọc khác nhau | Tạo bộ số không thuộc cùng trạng thái | Tính từ cùng evidence hoặc cơ chế nhất quán đã chứng minh |
| Coi raw received là applied | Nâng checkpoint khi biến đổi hoặc ghi đích còn lỗi | So run với staging/hiện trạng và chỉ xác nhận bước có bằng chứng |
| Dùng giờ Refresh story làm thời gian nguồn | Nhãn mới nhưng model hoặc dữ liệu cũ | Nối phiên source→đích→job import/query→phiên công bố |
| Đổi 120 triệu thành 120 VND hoặc bỏ mã tiền | So sai scale dù số nhìn giống nhau | Giữ amount, currency và scale trong contract và export |
| Tự loại bản gốc khi đã cộng dòng đảo | Đổi nghĩa chỉ tiêu tổng có dấu | Giữ cả K1/K2, dùng đúng dấu một lần |
| Dùng tài khoản quản trị nghiệm thu mọi người | Che khác biệt quyền hoặc rò rỉ tổng ngoài phạm vi | Oracle theo từng danh tính, thử các đường tiêu thụ được duyệt |
| Sửa amount ở báo cáo để bù chênh | Không còn truy được lỗi nguồn–đích | Sửa tầng gây lỗi rồi retest đúng chuẩn, không tạo số bù |
| Có ID snapshot nhưng không giữ dữ liệu/phương pháp | Không tái hiện được chuẩn khi có tranh luận | Giữ manifest, artifact được phép, quyền và thời hạn lưu phù hợp |

## Bài thực hành

Các bài độc lập. Dùng VND/triệu đồng, tổng có dấu và bốn dòng DT-06, trừ khi bài nói thêm dữ kiện. Không cần thao tác hệ thống SAP thật.

### Bài 1 — Chọn đúng oracle

Lập bảng count, tổng dương/âm/ròng, số A và số B tại 17:00,17:30,18:00. Đích chỉ có K1 nhưng người kiểm tra cho PASS vì nguồn 18:00 và đích đều 120. Chỉ ra ít nhất bốn bằng chứng bác bỏ quyết định ấy.

### Bài 2 — L2 đã sửa nhưng L3 chưa phục hồi

Đích hiện có K1/K2. Hợp đồng yêu cầu C18. Tính delta count và delta tiền toàn bộ, A, B; liệt kê khóa thiếu. Nếu so với C1730 thì kết quả ra sao và vì sao không được dùng kết quả đó để phát hành C18? Quy ước delta bằng đích trừ nguồn, count của nhóm rỗng là 0 cho phép tính.

### Bài 3 — Nguồn đã chạy tiếp

Ca độc lập: lúc 18:05 thêm A+10 hợp lệ thuộc tháng 6. Lúc 18:10 nguồn hiện hành có năm khóa/net 130, còn đích đúng C18 có bốn khóa/net 120. Bạn có source evidence C18 được giữ nguyên. Viết kết luận cho hồ sơ C18 và hồ sơ biên mới. Nếu evidence C18 đã mất, cần thay đổi mức khẳng định như thế nào?

### Bài 4 — Một bộ số chưa từng tồn tại

Nhật ký của fixture cho COUNT=1 đọc tại 17:00 và SUM=0 đọc tại 17:30. Một bảng đối soát lưu chúng chung trong dòng “Source 17:30”. Bóc tách lỗi, nêu bộ số đúng tại 17:30 và cách tạo bộ số kiểm soát nhất quán. Có được tự sửa count thành 2 rồi bỏ hai dấu vết đọc cũ không?

### Bài 5 — Nhận được không phải áp dụng xong

Monitor có dấu vết L3 đã được thu nhận, nhưng hiện trạng đích chỉ có K1 và không có bằng chứng K2/K3/K4 được áp dụng. Thiết kế một điều kiện Given–When–Then bắt lỗi nâng mốc hoàn tất quá sớm. Nêu số phải thấy sau nạp bù, sau replay và hai bằng chứng về biên ngoài tổng tiền.

### Bài 6 — Cùng nguồn nhưng khác quyền

Sau phục hồi, U-A thấy hai dòng/0; U-B thấy hai dòng/120; U-AB thấy bốn dòng/120. Trước phục hồi, U-B không có dòng. U-0 bị từ chối xem dữ liệu. Hãy đánh giá ba đề nghị: lấy 120 của U-AB làm số chuẩn cho U-A; coi không có dòng của B trước sửa giống 0 của A sau sửa; dùng ảnh lỗi mạng của U-0 làm bằng chứng quyền. Viết một ca export nghiệm thu đúng cho U-B.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở gợi ý cho sáu bài thực hành</summary>

**Bài 1.** C17: count 1, dương 120/âm 0/net 120, A120, B không dòng. C1730: count 2, dương 120/âm −120/net 0, A0, B không dòng. C18: count 4, dương 240/âm −120/net 120, A0/B120. Đích chỉ K1: count 1 thay 4; thiếu K2/K3/K4; A+120/B−120; dương 120 thay 240; âm 0 thay −120. Net delta 0 là kết quả bù chênh, không phải độ đầy đủ.

**Bài 2.** Đích K1/K2 có count 2/net 0. So C18: delta count −2, delta net −120; A count 2 so 2/delta 0, amount 0 so 0/delta 0; B count 0 so 2/delta −2, amount 0 so 120/delta −120. Thiếu K3/K4. So C1730, hai khóa và số đều khớp; chỉ chứng minh trạng thái đó trong fixture. Yêu cầu C18 chưa đạt, không lùi chuẩn hoặc đổi nhãn để ký.

**Bài 3.** C18: đối chiếu cùng evidence C18, đích bốn khóa/net 120 khớp chuẩn; vẫn phải qua field/quyền và các cổng khác. Biên mới: năm khóa/net 130, A10/B120; đích C18 chưa bắt kịp dòng +10. −10 của phép so nguồn hiện hành không được gọi là mất dữ liệu tại C18. Nếu mất evidence và không có lịch sử đủ, ghi không tái hiện được chính xác chuẩn C18; không dùng nguồn hiện hành hoặc bộ lọc ChangedAt để giả làm chuẩn cũ. Mở hồ sơ mới có phương pháp chốt hợp lệ.

**Bài 4.** COUNT và SUM đọc hai trạng thái; count 1/net 0 không phải chuẩn tại 17:30. Đúng C1730 là hai khóa K1/K2, dương 120/âm −120/net 0. Dùng một tập nguồn đã chốt hoặc cơ chế nhất quán được hỗ trợ để tính mọi số kiểm soát; giữ hai quan sát cũ như bằng chứng lỗi và tạo lượt tính mới. Sửa count tay rồi bỏ dấu vết không chứng minh đã thực hiện đúng và làm mất khả năng kiểm toán.

**Bài 5.** GWT: Given hợp đồng C18 và oracle bốn khóa nhưng đích chỉ K1, When monitor báo received L3 và tiến trình đề nghị nâng completed/published, Then chặn nâng mốc vì chưa chứng minh áp dụng K2/K3/K4 và chưa có đối chiếu đúng C18. Sau phục hồi phải bốn dòng/bốn khóa, amount 120/−120/75/45, A0/B120, dương 240/âm −120/net 120; replay giữ nguyên mọi field/count. Bằng chứng biên gồm phương pháp/định danh source evidence C18 và trạng thái run/request/subscriber hoặc biên tương ứng đã nối tới durable applied và manifest đích; không tự bịa checkpoint SAP từ nhãn L1–L3.

**Bài 6.** Cả ba đề nghị đều không đạt. U-A chỉ so chuẩn phạm vi A, hai khóa/net 0. B trước sửa count 0 là thiếu dữ liệu so chuẩn B hai khóa/net 120; A sau sửa count 2/net 0 là hai dòng bù trừ hợp lệ. Lỗi mạng không chứng minh chính sách từ chối. GWT export: Given phiên C18 đã đủ và U-B chỉ quyền B, When mở/export theo đường cần nghiệm thu, Then chỉ S1/B/2026/62001/10=75 và 62002/10=45, count 2/net 120, đúng kỳ/tiền/scale/phiên, không khóa A hoặc tổng ngoài quyền. U-0 phải được xác minh từ chối theo cơ chế quyền, không từ việc dịch vụ không hoạt động.

</details>

## Câu hỏi tự kiểm tra

1. Mốc nguồn, giờ truy vấn và phiên công bố trả lời ba câu hỏi nào khác nhau?
2. Vì sao lọc PostingDate tháng 6 không tự tạo được báo cáo “nguồn tại 18:00”?
3. Một timestamp hiện trạng có đủ dựng lại phiên trước khi field bị ghi đè không?
4. HANA có nhất quán ở câu lệnh có làm mọi request API trong pipeline cùng snapshot không?
5. Nguồn và đích cùng net 120 cần thêm những số kiểm soát nào trong DT-06?
6. Khi nào nên ghi HOLD khả năng so sánh, khi nào đã có thể ghi FAIL độ đầy đủ?
7. Phiên import SAC hoặc phạm vi quyền có thể làm hai báo cáo khác nhau mà không phải lỗi phép cộng như thế nào?

<details>
<summary>Mở gợi ý cho câu hỏi tự kiểm tra</summary>

1. Mốc nguồn xác định trạng thái chuẩn; giờ truy vấn ghi lúc quan sát; phiên công bố xác định dữ liệu đã duyệt mà người dùng nhìn thấy. Một giờ mới không tự làm biên cũ thành mới.
2. PostingDate xác định kỳ nghiệp vụ; dữ liệu được ghi nhận hoặc truyền tới sau đó vẫn có thể thuộc kỳ cũ. Cần trạng thái hoặc lịch sử có thể kiểm chứng ở biên được chọn.
3. Không. Timestamp không chứa giá trị cũ hoặc dòng đã xóa; phải có snapshot/lịch sử/cơ chế dựng lại đủ, nếu không giảm mức khẳng định.
4. Không. Phạm vi bảo đảm phải theo database transaction, dịch vụ, API và connector cụ thể. Không suy snapshot phân tán từ một tính chất của database.
5. Count vật lý và distinct, tập khóa thiếu/thừa, amount/field theo khóa, dương 240/âm −120, A0/B120 cùng source/target evidence và quyền. Hai count đúng cũng chưa loại được bù amount K3/K4.
6. HOLD khi chưa biết chuẩn nguồn thuộc biên nào hoặc không có phương pháp thu nhận đủ bằng chứng; FAIL khi chuẩn C18 đã chứng minh nhưng đích chỉ K1, thiếu ba khóa. Không dùng HOLD để che lỗi đã xác định, cũng không gán lỗi tiền cho dữ liệu khác biên.
7. SAC import có thể chưa dùng phiên upstream mới; hai danh tính có thể nhìn hai tập công ty khác nhau. Kiểm model/job/query/version và chuẩn theo quyền trước khi kết luận sai số; không cấp thêm quyền chỉ để ép bằng tổng.

</details>

## Checklist nghiệm thu mốc chốt số

- [ ] Chỉ tiêu có công thức, vai trò ngày, trạng thái và chính sách gốc–đảo rõ ràng.
- [ ] Hệ nguồn, object/query, edition/release và đường truy cập dự kiến đã xác định.
- [ ] Kỳ nghiệp vụ tách khỏi biên nguồn, thời điểm đọc và phiên công bố.
- [ ] Mốc thời gian có zone/offset, độ chính xác và quy ước biên rõ ràng.
- [ ] Khóa đủ hạt dữ liệu; giữ system, công ty, năm, chứng từ và dòng của fixture.
- [ ] Amount, currency và scale được giữ đúng từ nguồn tới export.
- [ ] Source evidence có phương pháp nhất quán được chứng minh, không chỉ có tên hoặc ảnh tổng.
- [ ] Mọi số kiểm soát nguồn được tính từ cùng evidence hoặc cùng bảo đảm nhất quán.
- [ ] Target evidence chỉ rõ raw/staging/hiện trạng/báo cáo và điểm áp dụng đã xác minh.
- [ ] Không nâng applied hoặc published chỉ từ dấu vết received hoặc giờ job thành công.
- [ ] Đã so count, tập khóa, field và tổng dương/âm/ròng theo từng công ty.
- [ ] Ba khóa thiếu của DT-06 được truy đúng L2/L3, không che bằng delta tổng 0.
- [ ] Sửa L2 chưa được coi là hoàn tất C18; L3 và các cổng liên quan đã được kiểm riêng.
- [ ] Replay giữ đúng bốn khóa, từng amount và phạm vi quyền.
- [ ] Source chuẩn cũ không bị ghi đè khi phát sinh biên mới; có bridge và hồ sơ riêng nếu đổi chuẩn.
- [ ] Mỗi danh tính có oracle và ca đọc/drill/export/từ chối đúng quyền.
- [ ] Phiên Datasphere/BW và SAC tiêu thụ đã được nối bằng evidence, không chỉ giờ Refresh.
- [ ] Quan sát lỗi, retest, giới hạn NOT_TESTED và người xác nhận được giữ trước khi công bố.

## Tài liệu tham khảo

Nguồn sau dùng để kiểm chứng khả năng và giới hạn sản phẩm, không cung cấp sẵn fixture DT-06 hoặc một bảo đảm snapshot chung cho mọi nguồn SAP. Chọn tài liệu theo edition/release/connection thực tế. Hồ sơ, tên bảng EDU, ID evidence, bảng quyết định và số liệu trong bài là thiết kế học tập.

1. [SAP HANA Cloud SQL Reference — SET TRANSACTION](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/20fdf9cb75191014b85aaa9dec841291.html): phạm vi nhất quán của isolation level trong database.
2. [SAP HANA Cloud SQL Reference — CURRENT_UTCTIMESTAMP](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/current-utctimestamp-function-datetime?locale=en-us): thời gian UTC của hệ thống, không phải biên nghiệp vụ tự động.
3. [SAP Datasphere — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): kiểm tổ hợp nguồn, đích và load type.
4. [SAP Datasphere — Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md): initial/delta, rủi ro khi ghép tác vụ riêng và run theo interval/lịch; bản tài liệu chính thức SAP-docs.
5. [SAP Datasphere — Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): thông tin monitor và run details theo loại flow.
6. [ABAP Platform — Operational Data Provisioning: Monitor Queues](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b5670aaaa2364a29935f40b16499972d/79c97b708ece4d0992050964aa25742f.html): góc nhìn queue, subscription, request và unit; đối chiếu công cụ monitor tương ứng của release đang dùng.
7. [SAP Analytics Cloud — About the Modeler](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/c319ef34cf3147f489a7fc099f10765e.html): Data Timeline và lịch sử job theo nguồn được chọn.
8. [SAP Datasphere — Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): bảo vệ dòng theo thiết kế quyền, giới hạn và lưu ý về đối tượng/space.
