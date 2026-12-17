# Cách ly lượt nạp chưa đạt điều kiện công bố

> **Trọng tâm bài học:** cách ly một ứng viên số liệu SAP chưa đủ điều kiện để lỗi nạp, mất chứng từ hoặc sai quyền không đi thẳng vào báo cáo. **Nguyên tắc cốt lõi:** công bố là một quyết định có phạm vi và bằng chứng riêng, không phải phần thưởng cho job xanh; tổng tiền khớp không cho phép bỏ qua tập khóa, số có dấu, biên dữ liệu và danh tính người xem.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt cách ly bản ghi lỗi, cách ly một ứng viên báo cáo và dừng tiến trình thu nhận.
2. Chốt đơn vị công bố gồm phạm vi, biên nguồn, phiên dữ liệu, công thức và quyền cần nghiệm thu.
3. Dùng DT-06 để ra quyết định khi tổng khớp nhưng thiếu dòng, sai công ty hoặc bị nhân bản.
4. Thiết kế cổng công bố giữ riêng quan sát lỗi, lần sửa, lần kiểm lại và phiên đã được chấp nhận.
5. Ánh xạ kiểm soát sang Datasphere, BW/4HANA và SAC mà không suy rằng mọi sản phẩm có cùng cơ chế cách ly.

## 1. Cách ly số liệu, không chỉ cách ly một thông báo lỗi

Một pipeline có thể kết thúc không lỗi kỹ thuật nhưng trả một số sai nghiệp vụ. Ví dụ: bộ lọc loại số âm được thực thi đúng như cấu hình, không có exception, nhưng làm mất chứng từ đảo. Một lượt khác chưa chạy nên không có bản ghi bị từ chối để đưa vào bảng lỗi. Cả hai vẫn làm báo cáo chưa đủ điều kiện phát hành.

Trong bài, **ứng viên** là một trạng thái dữ liệu có định danh và phạm vi rõ ràng đang chờ được kiểm chứng. **Cách ly** nghĩa là không cho ứng viên đó trở thành dữ liệu được người dùng tin là đã nghiệm thu. Dữ liệu và nhật ký cần cho xử lý vẫn được giữ ở nơi người có trách nhiệm được phép đọc; không xóa dấu vết hoặc sửa số tiền để làm biến mất lỗi.

### 1.1. Ba việc thường bị gọi chung là quarantine

| Việc cần làm | Đối tượng bị giữ lại | Điều việc đó chưa chứng minh |
|---|---|---|
| Cách ly bản ghi | Dòng thiếu khóa, sai kiểu, thiếu currency hoặc vi phạm quy tắc | Các dòng còn lại đã đủ cho báo cáo hay chưa |
| Cách ly ứng viên công bố | Toàn bộ phạm vi báo cáo chưa qua cổng nghiệm thu | Đường thu nhận cần dừng hoặc dữ liệu phải bị xóa |
| Tạm ngừng tiến trình | Một run, object hoặc lịch tải theo khả năng sản phẩm | Mọi bản sao đã thu nhận trước đó đều không còn được người dùng truy cập |

Bảng lỗi chỉ trả lời những lỗi mà cơ chế đã nhận diện. Nó không tự phát hiện chứng từ chưa từng được đọc. Tương tự, dừng replication không tự đóng một story SAC đang đọc bản sao cũ hoặc một view đã trỏ tới bảng chưa kiểm chứng.

Đơn vị kiểm soát phải bắt đầu từ câu hỏi: **người dùng sẽ hiểu phạm vi và độ đầy đủ của con số này như thế nào?** Nếu báo cáo được mô tả là doanh thu của A và B tới 18:00, không được lặng lẽ phát hành chỉ phần A đã tới 17:00.

### 1.2. Giữ ba trục trạng thái độc lập

Một hồ sơ có thể ghi đồng thời:

```text
TechnicalOutcome = COMPLETED
DataDecision     = FAIL_MISSING_KEYS
PublicationState = QUARANTINED
```

Các tên trên là **nhãn thiết kế học tập**, không phải danh sách status chuẩn của SAP. Khi triển khai, lưu thêm trạng thái native thật của flow/request/job và nguồn đọc trạng thái ấy; không thay tên SAP bằng nhãn tự đặt rồi gọi đó là bằng chứng.

- **Trạng thái kỹ thuật** cho biết tiến trình đã làm gì theo cấu hình của nó.
- **Kết luận dữ liệu** cho biết ứng viên có thỏa hợp đồng đã chốt hay không.
- **Trạng thái công bố** cho biết người dùng được phép tiêu thụ phiên nào, với nhãn phạm vi nào.

Một request thất bại có thể đã để lại dữ liệu trung gian. Một job thành công có thể đã loại dòng theo cấu hình. Một ứng viên đúng số cũng chưa được công bố nếu chưa thử đường truy cập của người dùng. Không dùng một trục để suy thay hai trục còn lại.

### 1.3. FAIL, HOLD và dữ liệu cũ được chấp nhận

**FAIL** khi đã có oracle đáng tin cho cùng biên và thấy khác biệt xác định: thiếu ba khóa, sai amount hoặc lộ dữ liệu ngoài quyền. **HOLD** khi chưa đủ bằng chứng để kết luận: chưa biết biên nguồn, chưa xác minh commit sau timeout, hoặc chưa thử quyền thực tế. Cả hai đều chặn công bố mới theo hợp đồng của bài, nhưng cách xử lý và người phụ trách khác nhau.

Nếu có một phiên cũ thực sự đã được nghiệm thu, có thể tiếp tục phục vụ phiên ấy **chỉ theo chính sách được duyệt**, kèm mốc cũ, giới hạn và thông báo phù hợp. Không đổi nhãn phiên cũ thành hiện tại. Nếu chưa có phiên nào được chấp nhận, trả trạng thái chưa có số đã nghiệm thu cho phạm vi yêu cầu; không biến nó thành doanh thu bằng 0.

DT-06 không cung cấp bằng chứng về một phiên công bố cũ đã được nghiệm thu. Vì vậy, tình huống chính dưới đây **không mặc định có một “last good 120” để tiếp tục phát hành**. Số 120 trước sửa chính là một kết quả thiếu dữ liệu cần bị ngăn hiểu là số cuối cùng.

## 2. Chốt hợp đồng công bố trước khi viết điều kiện chặn

### 2.1. Hợp đồng tối thiểu của DT-06

Bộ dữ kiện chuẩn dùng cho bài thuộc kỳ **06/2026**, sổ **0L**, múi giờ Việt Nam và đơn vị **triệu đồng**. Tất cả dòng đã ghi sổ, cùng tiền **VND**; không có thuế hay chuyển đổi tỷ giá. Chỉ tiêu là tổng giá trị có dấu theo ngày hạch toán. Dấu âm đã nằm trong amount, không đảo dấu lần thứ hai.

| Thành phần hợp đồng | Giá trị hoặc yêu cầu trong bài |
|---|---|
| Hệ thống nguồn | S1 |
| Phạm vi nghiệp vụ | Hai công ty A và B; kỳ 06/2026, sổ 0L |
| Vai trò ngày | Ngày hạch toán; không dùng giờ nhận ở đích thay ngày nghiệp vụ |
| Mốc đối chiếu | Đến hết 18:00 ngày 30/06, múi giờ Việt Nam |
| Measure | Tổng giá trị có dấu của các dòng doanh thu |
| Đơn vị | VND, scale triệu đồng; không cộng với số VND chưa quy đổi scale |
| Khóa dòng | Hệ thống, công ty, năm tài chính, số chứng từ, dòng |
| Chuẩn dữ liệu | Bốn dòng được liệt kê ở mục 3, gồm cả gốc và đảo |
| Chuẩn công bố | Đủ biên, đủ khóa và field; đúng dấu, công ty, quyền và phiên |
| Bằng chứng vận hành | Nhật ký từng lượt, phiên quy tắc và số dòng thực nạp |

“Kỳ 06/2026” ở đây là nhãn kỳ được cung cấp. Không tự suy thêm mã biến thể năm tài chính hoặc giá trị trường FiscalPeriod của một hệ thống SAP chưa được xác minh. Nếu triển khai cần các trường đó, bổ sung mapping được chủ nguồn xác nhận.

### 2.2. Một ứng viên phải có danh tính ổn định

Hồ sơ logic có thể chứa các trường sau:

```text
ScopeId:           DT06-C18-AB
CandidateId:       DT06-C18-Q0
ContractVersion:   DT06-SIGNED-V1
SourceEvidenceId:  DT06-SOURCE-C18
RuleVersion:       RULE-OLD
TargetGeneration:  EDU-G1
CandidateState:    QUARANTINED
SourceBoundary:    C18 theo phương pháp đã được xác minh
NativeRunRefs:     tham chiếu run/object/request thật khi chạy hệ thống
DecisionReasons:   MISSING_K2_K3_K4; COMPANY_MISMATCH
PublishedVersion:  NONE_FOR_THIS_SCOPE
```

Đây là **schema hồ sơ đề xuất**, không phải payload hay API SAP. `C18` là nhãn chuẩn của tình huống; không tự gán nó thành một TSN, token delta hoặc checkpoint native. `SourceEvidenceId` chỉ có giá trị khi nối được tới bằng chứng nguồn nhất quán, không phải vì một người đã điền chuỗi ký tự.

Phải cố định trạng thái ứng viên đang kiểm. Nếu bảng candidate tiếp tục thay đổi trong lúc chạy count, sum và thử quyền, ba phép thử có thể đọc ba trạng thái khác nhau. Có thể dùng snapshot/bản dựng bất biến hoặc cơ chế tương đương được tuyến và nền tảng hỗ trợ. Khi dữ liệu, mapping hay quyền thay đổi ảnh hưởng kết quả, tạo phiên ứng viên mới hoặc vô hiệu hóa kết luận cũ và kiểm lại; không dùng một dấu PASS cũ cho bytes/ngữ cảnh mới.

### 2.3. Không có “cách ly nửa lượt” nếu hợp đồng đòi toàn phạm vi

Hai dòng công ty A sau sửa cộng thành 0. Hai dòng công ty B cộng thành 120. Việc A đủ không cho phép ghi toàn phạm vi A+B đã đủ. Có hai thiết kế khác nhau:

1. **Công bố trọn phạm vi A+B:** tất cả phần bắt buộc phải đạt trước khi thay phiên phục vụ.
2. **Công bố từng phạm vi độc lập:** chỉ được làm khi yêu cầu, tiêu đề, quyền, lịch và quy tắc tổng hợp đã được thiết kế, phê duyệt riêng; tổng liên công ty không được giả là đã đủ khi một phần đang HOLD.

Bài chọn cách thứ nhất cho `DT06-C18-AB`. Không đổi nó sang cách thứ hai giữa lúc xử lý sự cố chỉ để có một số được hiển thị. Một cảnh báo trên dashboard cũng không tự hợp thức hóa việc phá vỡ hợp đồng trọn phạm vi.

### 2.4. Bản ghi lỗi và ứng viên bị cách ly cần liên kết, không đồng nhất

Một dòng bằng chứng lỗi nên giữ khóa liên quan, candidate/attempt, điều kiện thất bại, quan sát, nguồn chứng cứ và người xử lý. Nếu dòng chưa được đọc, không bịa một bản ghi raw cho nó; lưu **khóa thiếu kỳ vọng** từ oracle và trạng thái lượt chưa hoàn tất. Nếu lỗi là thiếu toàn đoạn delta, có thể chưa biết hết khóa thiếu; khi đó HOLD độ đầy đủ cho đoạn, không tuyên bố danh sách lỗi đã bao quát mọi dòng.

Không đưa credential, token, dữ liệu ngoài quyền hoặc toàn bộ raw rộng quyền vào thông báo cách ly. Người xử lý kỹ thuật cần đủ thông tin để lần về run; người duyệt nghiệp vụ cần công thức và số đúng theo công ty; người xem báo cáo thường chỉ cần phạm vi, mốc dữ liệu và lý do chưa có số chính thức.

## 3. Ví dụ hoàn chỉnh: tổng 120 đúng nhưng ứng viên phải bị cách ly

### 3.1. Bốn dòng chuẩn và hai lỗi độc lập trong đường nạp

Dùng tên ngắn K1–K4 cho khóa đầy đủ dưới đây. Tất cả thuộc hệ S1 và năm tài chính 2026.

| Khóa ngắn | Công ty | Chứng từ/dòng | Giờ ghi sổ 30/06 | Tham chiếu | Amount triệu VND | Lượt dự kiến |
|---|---|---|---|---|---:|---|
| K1 | A | 61001/10 | 16:20 | INV-A | +120 | L1 |
| K2 | A | 61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| K3 | B | 62001/10 | 17:40 | INV-B | +75 | L3 |
| K4 | B | 62002/10 | 17:50 | INV-B2 | +45 | L3 |

L1 chốt đến hết 17:00. L2 đọc sau 17:00 đến hết 17:30 nhưng quy tắc lọc số âm loại nhầm K2. L3 đọc sau 17:30 đến hết 18:00 nhưng bị bỏ qua khi tác vụ dừng. Các khoảng này là nhật ký thử; **không thay thế cơ chế theo dõi delta của nguồn SAP thực tế**.

Trước sửa, đích chỉ có K1. Có thể hệ thống ghi L2 đã hoàn tất kỹ thuật vì nó đã thực hiện đúng bộ lọc sai, còn L3 chưa chạy. Không được đổi “L3 chưa chạy” thành “L3 đọc thành công 0 dòng”. Cần giữ kế hoạch lượt, actual và trạng thái chưa xác minh riêng.

### 3.2. Oracle tại cùng biên 18:00

```text
A: +120 - 120       =   0 triệu VND, 2 khóa
B:  +75 + 45        = 120 triệu VND, 2 khóa
Tổng dương          = 240 triệu VND
Tổng âm             = -120 triệu VND
Tổng ròng           = 120 triệu VND, 4 khóa
```

| Phạm vi | Nguồn C18 | Đích trước sửa | Đích trừ nguồn |
|---|---:|---:|---:|
| A | 0 | 120 | +120 |
| B | 120 | 0 | −120 |
| Tổng | 120 | 120 | 0 |

Chênh tổng bằng 0 là kết quả của hai sai lệch bù nhau, không phải bằng chứng đầy đủ. Ứng viên Q0 thiếu K2/K3/K4 và sai cả hai công ty. Kết luận dữ liệu là FAIL; cổng công bố cho C18 phải đóng.

### 3.3. Các trạng thái ứng viên trong cùng quá trình sửa

| Ứng viên | Nội dung đã xác minh | Dòng/khóa | Dương | Âm | Ròng | A / B | Quyết định C18 |
|---|---|---:|---:|---:|---:|---|---|
| Q0 | Chỉ K1 | 1/1 | 120 | 0 | 120 | 120 / 0 | Cách ly: thiếu ba khóa |
| Q1 | K1 và K2 sau sửa lọc âm | 2/2 | 120 | −120 | 0 | 0 / 0 | Cách ly: L3 chưa đủ |
| Q1b | K1/K2/K3, dừng giữa L3 | 3/3 | 195 | −120 | 75 | 0 / 75 | Cách ly: thiếu K4, chưa xác nhận L3 |
| Q2 | K1–K4 đúng một bản | 4/4 | 240 | −120 | 120 | 0 / 120 | Qua phần số liệu; còn cổng quyền/công bố |

Đơn vị các số tiền trong bảng là triệu VND. Q1b là nhánh gián đoạn minh họa của quá trình sửa, không phải thay đổi bốn dòng chuẩn. Q2 chỉ được gọi là ứng viên đủ C18 khi có thêm bằng chứng rằng đúng phạm vi và đoạn nguồn đã được xử lý, không chỉ vì bốn dòng đã xuất hiện tình cờ.

Không phát hành Q1 với lý do “tạm thời doanh thu 0, rồi L3 sẽ tới”. Mốc yêu cầu là C18; chưa đủ B. Cũng không gộp Q0 và Q2 như hai lượt doanh thu rồi cộng thành 240. Chúng là hai trạng thái của cùng phạm vi báo cáo.

### 3.4. Phép thử phát hiện lỗi ngoài số tổng

Các ca sau **độc lập**, mỗi ca bắt đầu lại từ Q2 chuẩn; không cộng dồn lỗi hoặc delta giữa các hàng.

| Ca | Thay đổi sai duy nhất | Quan sát | Cổng bắt được |
|---|---|---|---|
| E1 | Nhân thêm K1 và K2 | 6 dòng/4 khóa, dương360, âm−240, net120; A0/B120 | Tính duy nhất và số kiểm soát theo dấu |
| E2 | K3 thành80 và K4 thành40 | Vẫn4/4, dương240, âm−120, net120; A0/B120 | So amount từng khóa; K3+5, K4−5 |
| E3 | K2 mang công ty B thay A | Net120 và dương/âm vẫn chuẩn, A120/B0 | Tập khóa đầy đủ: thiếu K2 của A, thừa khóa B/61002/10 |
| E4 | K2 bị đổi dấu lần nữa thành+120 | Dương360, âm0, net360; A240/B120 | Quy tắc dấu/field so nguồn |
| E5 | Bỏ riêng K1, vẫn giữ K2/K3/K4 | 3/3, dương120, âm−120, net0; A−120/B120 | Không lọc gốc riêng khi đã tính cả gốc và đảo |

E2 cho thấy bảng công ty và tổng dương/âm cũng chưa đủ. Cách ly cần tập kiểm soát nhiều lớp; không chọn một con số duy nhất rồi nới dung sai khi nó gây bất tiện. Số liệu của bài không có làm tròn hoặc FX, nên không được dùng “sai số tỷ giá” để giải thích các lỗi này.

### 3.5. Vì sao chọn thiết kế này?

1. **Cách ly toàn ứng viên C18 thay vì chỉ dòng K2:** K3/K4 chưa được đọc không xuất hiện trong error stack. Giữ riêng K2 mà công bố phần còn lại vẫn sai độ đầy đủ.
2. **Giữ raw/nhật ký và ứng viên lỗi:** cần biết K2 bị loại ở đâu, L3 chưa chạy hay đã ghi một phần. Xóa Q0 hoặc sửa lịch sử làm mất bằng chứng 120 cũ đến từ đâu.
3. **Dựng ứng viên mới có khóa:** chạy bù phải khôi phục đúng ba dòng thiếu và không cộng lại K1. Khi giao lại L3, K3/K4 không trở thành doanh thu mới.
4. **Tách cổng số liệu, quyền và công bố:** Q2 đúng toán không cho phép U-A xem công ty B, cũng không chứng minh SAC đã đọc đúng phiên.
5. **Ràng buộc quyết định vào cùng phiên:** kiểm Q2 rồi cho báo cáo đọc một bảng đang nhận dữ liệu khác có thể công bố trạng thái chưa từng được nghiệm thu.

### 3.6. Phiếu nghiệm thu đầu-cuối đã điền

Hồ sơ học tập `QUAR-DT06-C18-V1` gồm oracle bốn khóa, quan sát Q0, rule cũ/mới, nhật ký L1–L3, các ứng viên sau sửa và manifest công bố. Những quan sát dưới đây là **giả lập để hướng dẫn cách kết luận**, không phải log của một hệ thống SAP đã chạy.

| Cổng | Given — điều kiện | When — thao tác | Then — quan sát/điều kiện bắt buộc |
|---|---|---|---|
| G1 — căn chỉnh | Hợp đồng C18, oracle nguồn đúng quyền | So Q0 với chuẩn cùng biên | Thấy thiếu K2/K3/K4 và A+120/B−120; FAIL dữ liệu, cách ly Q0 |
| G2 — dấu và L2 | Chứng cứ raw có K2 hoặc tuyến hỗ trợ đọc lại | Sửa tầng lọc và xử lý lại phần L2 theo thủ tục | Q1 có hai khóa A, net0; chỉ sửa L2 chưa mở cổng C18 |
| G3 — đủ L3 | Giữ Q1 và phần L3 cần khôi phục | Áp K3/K4 theo semantics đã chọn | Q2 đúng4/4, A0/B120, dương240/âm−120/net120; đủ chứng cứ tới C18 |
| G4 — replay | Q2 cùng biên và dữ liệu giao lại L2/L3 | Chạy lại qua cơ chế đã kiểm chứng | Vẫn4/4, K2−120/K3+75/K4+45 mỗi khóa một bản; không net195 hoặc240 |
| G5 — quyền | Q2 và U-A/U-B/U-AB/U-0 | Đọc, truy ngược và export qua đường tiêu thụ | U-A2/0, U-B2/120, U-AB4/120; U-0 không đọc chi tiết hoặc tổng |
| G6 — manifest | Các cổng dữ liệu/quyền đã có bằng chứng và phê duyệt | Chọn phiên phục vụ C18 theo thiết kế được hỗ trợ | Report và export cùng CandidateId/biên/đơn vị; raw/Q0 không thành đường đọc vòng |
| G7 — đóng sự cố | Phiên mới đã được kiểm tra từ phía người dùng | Đối chiếu lại sau công bố và kiểm lịch tiếp | Giữ quan sát lỗi/retest, mốc thực tế, người xác nhận; không xóa sự cố cũ |

Nhánh ngoại lệ của G3: nếu timeout sau khi K3 đã được ghi, actual là Q1b với ba khóa/net75. Không tự đặt “chưa ghi gì”. Tiếp tục sai bằng append cả K3/K4 làm năm dòng/bốn khóa, dương315/âm−120/net195. Retest G3-R phải xác minh durable K3, tiếp tục theo thủ tục đúng và trở lại Q2; giữ cả attempt timeout và attempt khôi phục.

Nhánh ngoại lệ của G5: nếu U-A đọc được bốn khóa/net120 thì FAIL quyền dù Q2 đúng cho U-AB. Không “sửa” bằng cách đưa tổng0 vào một tile riêng nhưng giữ đường export/raw rộng quyền. Sửa ở lớp thực thi quyền được phép rồi thử lại mọi đường bị ảnh hưởng.

**Kết luận mẫu:** phép tính và thiết kế cách ly trên fixture đã có oracle; Q0/Q1/Q1b không đủ công bố C18. Q2 chỉ chuyển sang sẵn sàng công bố sau G3/G4/G5 và bằng chứng cùng phiên. Hỗ trợ tuyến thật, trạng thái run/request, commit, hiệu năng, quyền runtime và thao tác chọn phiên production vẫn `NOT_TESTED` nếu chưa thực hiện. Người phụ trách nghiệp vụ ký công thức/số theo công ty; phát triển bàn giao khóa và quy ước bản đảo; phân tích giữ đối soát/thử quyền; vận hành giữ điểm dừng, chạy bù, lịch kế tiếp và thời điểm công bố lại.

**Bản ghi chuyển giao cuối ví dụ** không được đánh đồng kết quả tính tay với xác nhận sản phẩm thật:

| Trường quyết định | Giá trị đã điền cho bài mẫu |
|---|---|
| Loại bằng chứng | `FIXTURE_ORACLE`; các quan sát Q0–Q2 là mô phỏng có kiểm soát |
| Phạm vi và ứng viên | `DT06-C18-AB`, `DT06-C18-Q2`, contract `DT06-SIGNED-V1` |
| Phần số liệu đã kiểm | Bốn khóa chuẩn, từng amount đúng; A0/B120, dương240/âm−120/net120 triệu VND |
| Kết quả quyền kỳ vọng | U-A:2/0; U-B:2/120; U-AB:4/120; U-0:không chi tiết/tổng. Đây là oracle, không phải actual runtime |
| Phần còn chờ | Bằng chứng nguồn/applied cùng biên, replay thực tế, quyền và các đường tiêu thụ, cơ chế chọn phiên, người duyệt |
| Quyết định công bố thực tế | `HOLD`; chưa tạo phiên `PUBLISHED`, chưa có thời điểm công bố hay người ký production |

Khi triển khai, gắn actual và tham chiếu bằng chứng vào từng cổng trước khi người có trách nhiệm đổi quyết định. Một chữ `PASS` trên phiếu tính tay không điền thay các trường còn chờ.

## 4. Thiết kế cổng cách ly trong đường dữ liệu

### 4.1. Luồng logic tách candidate khỏi consumption

```mermaid
flowchart TD
    A["Nguồn SAP và bằng chứng biên"] --> B["Thu nhận cùng native run refs"]
    B --> C["Raw và nhật ký đúng quyền"]
    C --> D["Dựng ứng viên có CandidateId"]
    D --> E["Kiểm biên, khóa, field và đơn vị"]
    E --> F{"Đủ bằng chứng và khớp?"}
    F -->|"Không hoặc chưa rõ"| Q["Cách ly ứng viên, giữ lý do"]
    Q --> R["Sửa nguyên nhân, tạo retest liên kết"]
    R --> D
    F -->|"Có"| G["Thử quyền và đường tiêu thụ"]
    G --> H{"Đúng quyền và cùng phiên?"}
    H -->|"Không"| Q
    H -->|"Có"| I["Xác nhận phạm vi và người duyệt"]
    I --> J["Chọn phiên phục vụ theo thiết kế"]
    J --> K["Report và export đọc phiên đã nhận"]
    K --> L["Đối chiếu sau công bố"]
```

Sơ đồ là kiến trúc logic. Nó không khẳng định có một nút SAP tên “Quarantine Candidate” hoặc một giao dịch đổi pointer dùng chung cho mọi target. Phải lựa chọn cách hiện thực và kiểm chứng đặc tính đọc nhất quán của nền tảng thực tế.

### 4.2. Các cổng bắt buộc và dữ kiện còn thiếu

Tối thiểu, quyết định phải xét:

- Đúng contract, hạt, danh tính nguồn và phương pháp chốt biên.
- Phần initial/delta cần cho biên đã được xác minh ở đích; received khác applied.
- Khóa bắt buộc không null/rỗng, không trùng ở hiện trạng và không thiếu/thừa so oracle.
- Amount, currency, scale, công ty, kỳ và tham chiếu đúng cho từng khóa cần kiểm.
- Tổng có dấu, dương/âm và nhóm bắt buộc khớp; không dùng chúng thay so field.
- Dòng bị loại, chưa đọc, lỗi và đang chờ được phân loại, có ảnh hưởng tới phạm vi hay không.
- Người xem chỉ nhận phạm vi được phép ở report, truy ngược, export và đường đọc liên quan.
- Quyết định cùng phiên với dữ liệu thực sự được chọn phục vụ; có người chịu trách nhiệm và bằng chứng.

Nếu thiếu bằng chứng biên, không được đặt `MissingKeys=0` chỉ vì phép anti-join trên hai tập đang có trả rỗng. Cả nguồn trích mẫu và đích có thể cùng thiếu một đoạn. Giá trị **chưa biết** phải giữ khác số0 đã kiểm chứng.

### 4.3. Mã giả đánh giá, không phải lệnh đổi trạng thái SAP

```text
evaluate(candidate, contract, evidence):
    require candidate is fixed for the evaluation
    failures = empty set
    unresolved = empty set
    if contract/schema/scope does not match the evidence:
        failures.add("NOT_COMPARABLE")
    if evidence does not establish source boundary or target applied extent:
        unresolved.add("BOUNDARY_OR_COMPLETENESS_UNPROVEN")
    if a comparable source oracle is available for the checks:
        if keys are invalid or duplicated or key sets differ:
            failures.add("KEY_CONTROL")
        if required fields or signed/group controls differ:
            failures.add("DATA_CONTROL")
    else:
        unresolved.add("COMPARABLE_ORACLE_UNAVAILABLE")
    if a known blocking rejected/unresolved record remains in required scope:
        failures.add("REQUIRED_RECORD_UNRESOLVED")
    if consumer authorization or publication-path evidence is not available:
        unresolved.add("CONSUMPTION_NOT_VERIFIED")
    else if consumer authorization or publication-path test fails:
        failures.add("CONSUMPTION_CONTROL")
    if failures is not empty:
        return FAIL(reasons=failures, pending_evidence=unresolved)
    if unresolved is not empty:
        return HOLD(reasons=unresolved)
    return READY_FOR_APPROVAL(candidate identity, contract identity, evidence refs)
```

Mã giả gom mọi lỗi đã chứng minh và mọi bằng chứng còn thiếu trước khi chọn trạng thái. Ví dụ, thiếu K2/K3/K4 đã được chứng minh vẫn là FAIL dù quyền chưa được thử; lưu phần quyền trong `pending_evidence`, không trả HOLD sớm rồi làm mất lý do lỗi. Phép so chỉ có giá trị khi oracle và ứng viên so sánh được; không tính diff từ hai phạm vi khác nhau rồi gọi đó là sai dữ liệu.

`READY_FOR_APPROVAL` chưa phải `PUBLISHED`. Mã giả minh họa thứ tự ra quyết định, không chạy trên SAP và không tự cấp quyền công bố. Với lỗi đã biết như Q0 thiếu K2/K3/K4, ghi FAIL cụ thể; không dùng HOLD chung chung để che lỗi xác định. Có thể đồng thời lưu các blocker khác chưa biết, nhưng lý do đã chứng minh phải được giữ.

Sau khi được duyệt, cơ chế phục vụ phải bảo đảm người đọc không thấy trạng thái pha trộn chưa kiểm. Nếu nền tảng không cung cấp cách đổi phiên đáp ứng yêu cầu, chọn phương án khác được hỗ trợ hoặc giữ HOLD; không giả định một câu UPDATE metadata tự bảo đảm tính nguyên tử cho mọi client/cache.

### 4.4. Hợp đồng đọc chỉ lấy phiên được chấp nhận

Ví dụ SQL **chỉ đọc** sau mô tả một cách chọn dữ liệu trong mô hình học tập. `EDU_*` là các bảng logic tự thiết kế, không phải bảng hệ thống SAP. Không thực thi trên hệ thống thật khi chưa hiện thực/kiểm chứng schema và chính sách tương ứng.

```sql
SELECT
    p.PublicationId,
    p.ScopeId,
    d.CandidateId,
    d.SourceSystem,
    d.CompanyCode,
    d.FiscalYear,
    d.AccountingDocument,
    d.LineItem,
    d.SignedAmount,
    d.Currency
FROM EDU_CANDIDATE_ROWS d
JOIN EDU_PUBLICATION_MANIFEST p
  ON p.CandidateId = d.CandidateId
 AND p.ContractVersion = d.ContractVersion
WHERE p.ScopeId = 'DT06-C18-AB'
  AND p.PublicationState = 'PUBLISHED';
```

Điều kiện trên chỉ có ý nghĩa khi manifest có đúng **một lựa chọn hiện hành cho mỗi ScopeId** theo thiết kế, không nối nhiều bản công bố của cùng phạm vi. Cần kiểm tính duy nhất ấy; không dùng `DISTINCT` để giấu việc một candidate bị nối hai lần. Nếu cần xem lịch sử, cho người dùng chọn PublicationId rõ ràng và không cộng nhiều phiên như nhiều giao dịch.

Truy vấn cũng **chưa thể hiện đầy đủ cơ chế phân quyền runtime**. Điều kiện chọn phiên không thay quyền theo công ty; DAC hoặc cơ chế quyền tương ứng phải được áp đúng đối tượng/đường tiêu thụ. Dữ liệu raw/candidate không được vô tình trở thành một đường đọc khác bỏ qua manifest.

### 4.5. Không làm mất delta trong lúc cách ly

Cách ly công bố không nhất thiết phải dừng thu nhận. Có thể tiếp tục thu vào vùng hạn chế để bảo toàn thay đổi và chứng cứ, trong khi phiên tiêu thụ chưa thay. Điều này cần đủ dung lượng, retention, khả năng replay và kiểm soát quyền. Không để báo cáo đọc trực tiếp vùng đang nhận ấy rồi gọi đó là cách ly.

Nếu buộc phải tạm ngừng, chọn thao tác được hỗ trợ cho đúng flow, source, mode và lịch. Ghi điểm đã nhận, đã áp dụng và phần còn có thể đọc lại. Sau phục hồi, chứng minh continuity và replay; không chỉ nâng watermark lên giờ hiện tại để làm hết backlog. Dừng quá lâu có thể tạo rủi ro tài nguyên hoặc khả năng đọc lại; đặt người theo dõi và điều kiện đổi sang phương án khôi phục đã được duyệt.

Không sửa/xóa bút toán doanh thu thật để tạo lại một sự kiện delta cho dễ kiểm thử. Việc sửa trong bài nằm ở filter, mapping, cách áp dụng và fixture có kiểm soát. Chứng từ gốc/đảo vẫn giữ đúng nghiệp vụ.

## 5. Đặt kiểm soát trong từng sản phẩm SAP

### 5.1. SAP Datasphere: monitor không phải cổng nghiệm thu nghiệp vụ

[Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html) cung cấp trạng thái, chi tiết và số đo của flow/run. Dùng chúng để nối candidate tới object và lần chạy, giữ lỗi cần xử lý. Số dòng nguồn/đích của một run không tự thay oracle C18 hoặc chứng minh mọi consumer đã thấy phiên được duyệt.

[Run settings](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html) và [quản lý run hiện hữu](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md) phân biệt cách vận hành theo interval/lịch và pause/resume/stop. Với flow có lịch, cần xử lý lịch theo tài liệu, không mặc định có thể pause run giống flow dài hạn. Các thao tác đó điều khiển thu nhận, không phải một hàng rào tự động thu hồi tất cả bản sao tiêu thụ.

Phương án candidate–manifest ở mục4 là thiết kế dự án. Phải kiểm các đối tượng phụ thuộc, view persisted, analytic model, export và bản sao SAC. Chặn riêng một task downstream là chưa đủ nếu người dùng vẫn có quyền đọc bảng đích đang thay đổi. Không dùng một thuộc tính hiển thị hoặc màu của monitor làm cơ chế bảo vệ dữ liệu.

### 5.2. BW/4HANA: đọc cấu hình error handling trước khi tin màu request

Tài liệu [Options for Error Handling của BW/4HANA](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?version=2021.00) mô tả các lựa chọn DTP có hành vi khác nhau đối với request, dòng hợp lệ và error stack. Có lựa chọn cho phép dòng hợp lệ sẵn sàng báo cáo dù vẫn còn dòng lỗi. Vì vậy, không suy request xanh nghĩa là đầy đủ nghiệp vụ.

Đối chiếu đúng release, đối tượng đích và chế độ thực thi trước khi chọn cấu hình. Cổng công bố trọn phạm vi phải phù hợp hành vi ấy; không đổi overall status bằng tay chỉ để qua chuỗi sau. Error stack hỗ trợ xử lý lỗi nhận diện được, nhưng không chứng minh L3 đã được đọc. Việc sửa và chạy error DTP theo cơ chế sản phẩm vẫn phải nối về cùng khóa/biên và được kiểm lại trước khi nhận ứng viên.

Không áp nguyên xi cấu hình BW/4HANA sang Datasphere hoặc BW bridge. Bài dùng ví dụ để chỉ ra ranh giới kỹ thuật–nghiệp vụ, không cung cấp một cấu hình DTP đúng cho mọi hệ thống.

### 5.3. SAC: upstream PASS không tự sửa một bản import đã thiếu dòng

Trong SAC, [About the Modeler](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/c319ef34cf3147f489a7fc099f10765e.html) phân biệt cả tình trạng refresh một phần có dòng bị từ chối. [Update and Schedule Models](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/6aa6a99d4eb5467896c4fd47bc9c7642.html) hướng dẫn xem chi tiết job và tải các dòng bị từ chối khi có. Vì vậy, phải kiểm đúng model/job/import mode và phiên story thực sự dùng, không chỉ đọc chữ thành công ở một tầng.

Với live consumption, kiểm phiên/phạm vi do mô hình nguồn phục vụ. Với import, bản sao SAC là một trạng thái cần nghiệm thu riêng; upstream đã đủ bốn khóa không chứng minh lần import mới đủ. Nếu thiết kế cần giữ bản được duyệt trong lúc thử ứng viên, dùng phương án tách/kiểm soát truy cập và phát hành phù hợp khả năng model hiện hành; không hứa một thao tác đổi model nguyên tử khi chưa kiểm chứng.

Data locking phục vụ quy trình planning không đồng nghĩa cơ chế cách ly độ đầy đủ của một import báo cáo. Thông báo “đang xử lý” trên story không bảo vệ đường export nếu dữ liệu lỗi vẫn được model cung cấp.

### 5.4. Quyền tiêu thụ và quyền điều tra là hai phạm vi

[Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a032e51c730147c7a1fcac125b4cfe14.html) và [Viewing Object Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/b338e4aa7e7e494eb68c383720ebfd3a.html) yêu cầu hiểu đúng object và đường truy cập. Không coi mọi quyền preview/modeling là quyền của người tiêu thụ báo cáo. Thử bằng danh tính và đường consumption cần nghiệm thu, bao gồm export và raw nếu có đường được cấp.

Cần đặc biệt kiểm ranh giới space: tài liệu DAC nêu bảo vệ mức dòng có thể bị đi vòng khi view còn trong chính space của nó; việc thực thi được nêu cho view chia sẻ sang space khác hoặc được SAC tiêu thụ bên ngoài space. Vì thế, giới hạn người có quyền điều tra/modeling trong space chứa dữ liệu và thử riêng đường phục vụ; không dùng DAC như lời hứa chặn mọi thao tác nội bộ. Công cụ `View as User` chỉ mô phỏng DAC đã deploy trong space hiện tại, có giới hạn với nguồn chia sẻ; nó hỗ trợ điều tra chứ không thay thử kết nối tiêu thụ thật.

Theo DT-06, U-A chỉ nhận K1/K2, U-B chỉ K3/K4, U-AB nhận bốn khóa, U-0 không nhận chi tiết hay tổng. Người điều tra được cấp quyền khác phải lưu bằng chứng ở đúng nơi; không gửi raw rộng quyền vào thông báo cho U-A. Một catalog/view đã được expose không tự chứng minh ứng viên đã được duyệt về chất lượng; exposure và kiểm soát phiên phải khớp nhau.

## 6. Bộ ca kiểm thử độc lập cho hàng rào công bố

Mỗi ca bắt đầu từ baseline được ghi, không nối các lỗi thành một chuỗi giao dịch trừ khi mô tả nói rõ. “Cách ly thành công” nghĩa là hệ thống giữ đúng dữ liệu chưa được nhận ra khỏi đường công bố và giữ bằng chứng; không có nghĩa dữ liệu lỗi tự trở thành đúng.

| Mã | Điều kiện/thao tác | Kết quả mong đợi và quyết định |
|---|---|---|
| T01 | Q0 chỉ K1, net120 | FAIL thiếu K2/K3/K4; không công bố C18 dù net khớp |
| T02 | L2 báo thành công kỹ thuật nhưng loại K2 | Giữ native status, thêm FAIL dữ liệu; không coi0 rejected kỹ thuật là đủ nguồn |
| T03 | L3 chưa chạy | Số đọc chưa xác minh, không điền0; HOLD/FAIL độ đầy đủ tùy bằng chứng đã có |
| T04 | Chỉ khôi phục K2 | Q1 hai khóa/net0; còn thiếu B, cổng C18 đóng |
| T05 | L3 dừng sau K3 | Q1b ba khóa/net75; không nâng completed boundary thành C18 |
| T06 | Tiếp tục sai bằng append K3/K4 từ T05 | 5 dòng/4 khóa, net195; FAIL replay/tính duy nhất |
| T07 | Khôi phục đúng ba dòng thiếu từ Q0 | Q2 bốn khóa, A0/B120, dương240/âm−120/net120; chờ các cổng còn lại |
| T08 | Q2 giao lại cùng L2/L3 | Vẫn4/4, từng amount không đổi; giữ nhật ký attempt thay vì thêm doanh thu |
| T09 | Q2 nhân thêm K1/K2 | 6/4, dương360/âm−240/net120; cách ly dù công ty khớp |
| T10 | Q2 đổi K3/K4 thành80/40 | Count/tổng/công ty khớp; diff từng khóa+5/−5, FAIL |
| T11 | Q2 đổi công ty của K2 thành B | Thiếu khóaA/61002/10, thừaB/61002/10; A120/B0, FAIL |
| T12 | Candidate thay đổi sau kiểm G3 | Bằng chứng cũ không còn đủ; giữ cổng đóng và kiểm phiên mới |
| T13 | Chưa có bản được duyệt cho C18 | Trả trạng thái chưa có số đã nghiệm thu; không tự trả0 hoặc dùng Q0 |
| T14 | Có phiên khác biên đã được duyệt theo ca riêng | Chỉ phục vụ theo chính sách/nhãn biên cũ; không gắn tên C18 |
| T15 | U-A thấy K1–K4 hoặc tổng120 | FAIL quyền; không dùng U-AB làm bằng chứng thay U-A |
| T16 | U-0 gặp lỗi mạng | BLOCKED thử quyền, không ghi PASS từ chối; thử lại khi dịch vụ hoạt động |
| T17 | Report đúng Q2 nhưng export/raw đọc Q0 hoặc rộng quyền | FAIL đường công bố; sửa và retest toàn bộ đường liên quan |
| T18 | SAC import chỉ có K1 dù nguồn Q2 đủ | Cách ly ứng viên SAC cho C18; nguồn PASS không thay đích PASS |
| T19 | Hai manifest hiện hành cho cùng ScopeId | Chặn vì chọn phiên không duy nhất; không UNION/nhân join hoặc dùng DISTINCT che lỗi |
| T20 | Sau công bố phát hiện candidate đã lọt sai | Giữ incident/phiên lỗi, áp phương án ngăn sử dụng hoặc quay về bản hợp lệ theo phê duyệt; không xóa lịch sử và không tự ký phiên thay thế |

Ở T20, nếu bản trước cũng không được chứng nhận cho phạm vi cần dùng thì không gọi đó là rollback an toàn. Có thể phải ngừng cung cấp số chính thức cho phạm vi ấy trong lúc khôi phục. Quyết định này khác xóa chứng từ nguồn và phải được phối hợp theo trách nhiệm đã chốt.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong tình huống | Cách sửa có thể kiểm chứng |
|---|---|---|
| Công bố vì job xanh | Q0 lọt vào report với120 | Tách technical/data/publication; kiểm G1–G6 trên cùng phiên |
| Chỉ cách ly K2 ở bảng lỗi | K3/K4 chưa đọc vẫn mất | Kiểm completeness của toàn phạm vi C18, gồm lượt chưa chạy |
| Đổi L3 chưa chạy thành0 dòng | Giả bằng chứng nguồn không có dữ liệu | Giữ NOT_RUN/UNKNOWN logic và native evidence; không điền0 |
| Chỉ nhìn net | A+120/B−120 bù nhau | Đối chiếu công ty, tập khóa, dấu và field |
| Chỉ nhìn net và công ty | Cặp K1/K2 trùng vẫn A0/B120 | Kiểm physical/distinct và multiplicity từng khóa |
| Chỉ nhìn count và subtotal | K3=80/K4=40 vẫn qua | So amount theo khóa, giữ delta có dấu từng dòng |
| Công bố Q1 để có số tạm | Người dùng hiểu0 là đủ C18 | Giữ cách ly; chỉ có sản phẩm phạm vi khác khi được thiết kế/duyệt riêng |
| Xóa raw/log để hết cảnh báo | Mất nguyên nhân và khả năng replay | Hạn chế quyền truy cập, giữ lineage và chính sách lưu bằng chứng |
| Retry toàn lô bằng append | Q1b thành195 | Xác minh đã commit; áp dụng đúng semantics khóa rồi retest |
| Đổi tên candidate thành PUBLISHED | Không có bằng chứng đúng phiên | Ràng buộc manifest với candidate/contract/evidence và người xác nhận |
| Đánh giá trong bảng đang biến đổi | Count, sum, quyền thuộc nhiều trạng thái | Dùng trạng thái cố định/phiên nhất quán theo khả năng nền tảng |
| Dùng pause thay hàng rào consumption | Bản sao/export lỗi vẫn đọc được | Kiểm mọi đường tiêu thụ, tách vùng thu nhận và phục vụ |
| Dùng admin preview nghiệm thu U-A | Bỏ sót mở rộng quyền | Thử danh tính thật qua consumption, có cả ca allow/deny |
| Sửa amount bằng tay để tổng đúng | Dữ liệu không còn truy chứng từ | Sửa filter/mapping/cách áp dụng đúng nguyên nhân, không bù tiền giả |
| Ghi đè bằng chứng FAIL thành PASS | Không biết thay đổi nào đã chữa lỗi | Lưu attempt lỗi, rule mới và retest liên kết với baseline |
| Giữ số cũ nhưng cập nhật nhãn mới | Người dùng tin số hiện tại | Giữ biên/PublishedAt thật và chính sách stale; không giả phiên mới |

## Bài thực hành

Các bài độc lập. Dùng bốn khóa DT-06, cùng C18, VND/triệu đồng và số nguồn120/−120/75/45 nếu đề không nêu biến thể. Không cần thực hiện giao dịch hay sửa dữ liệu SAP thật; hãy tính oracle và viết hồ sơ thiết kế.

### Bài 1. Chọn đúng ứng viên được phép tiến tới duyệt

Có ba ứng viên: A chỉ K1; B có K1/K2; C có K1–K4 đúng một bản. Native job của cả ba đều ghi thành công theo cấu hình riêng. Hãy tính count/net/A/B của từng ứng viên, lý do cách ly và những bằng chứng C còn phải có trước công bố.

### Bài 2. Các tổng cùng đúng

Từ Q2 chuẩn, ca X thêm một bản K1 và K2; ca Y giữ bốn khóa nhưng K3=80/K4=40. Tính physical count, distinct count, dương/âm/net và bảng công ty. Chỉ ra phép kiểm nhỏ nhất phân biệt từng ca với chuẩn, rồi viết một tiêu chí Given–When–Then không dựa riêng net.

### Bài 3. Gián đoạn giữa L3

Sau sửa L2, lần chạy L3 ghi được K3 rồi timeout trước K4. Tiến trình chưa biết dữ liệu có commit hay chưa. Có người đề nghị đánh dấu L3 đã hoàn tất vì nguồn đã trả cả hai dòng; người khác đề nghị append lại cả hai. Hãy phân biệt việc cần xác minh với số đã biết trong giả định K3 đã commit, tính kết quả append sai và nêu retest đúng.

### Bài 4. Không có phiên cũ được chấp nhận

Báo cáo hiện đang hiển thị120 từ Q0 nhưng chưa có bằng chứng phiên nào đạt C18. Người vận hành đề nghị giữ120, đổi nhãn “đã cập nhật18:00”, đưa banner màu vàng và công bố lại. Hãy nêu điều sai trong đề nghị, thiết kế phản hồi phù hợp cho người xem và hồ sơ cần giữ. Nếu một ca độc lập thực sự có bản C17 đã được nghiệm thu, điều kiện phục vụ C17 khác ở đâu?

### Bài 5. Report đúng nhưng export sai

Q2 đã đủ. U-A mở story thấy hai dòng A/net0, nhưng export cho ra cả bốn dòng/net120. U-B thấy hai dòng B/net120. U-0 gặp lỗi kết nối khi thử mở. Hãy quyết định cổng G5/G6, xác định đối tượng cần kiểm và viết retest có tập khóa cụ thể; có được dùng U-B/net120 để kết luận mọi quyền đúng không?

### Bài 6. Bằng chứng thay đổi sau khi được ký

Ứng viên C có bốn khóa chuẩn và đã qua đối soát. Sau đó một lần import độc lập thay K3=80/K4=40 trong cùng bảng, không đổi CandidateId; manifest vẫn trỏ tên cũ. Hai người ký chỉ lưu count4 và net120. Hãy giải thích vì sao chữ ký không đủ, tính delta theo khóa, thiết kế cách gắn quyết định vào phiên và viết câu kết luận chỉ đúng phạm vi đã kiểm chứng.

## Câu hỏi tự kiểm tra

1. Cách ly bản ghi lỗi khác cách ly một ứng viên báo cáo như thế nào?
2. Vì sao Q0 và Q2 cùng120 nhưng chỉ một ứng viên qua được phần dữ liệu?
3. Tại sao “không có dòng lỗi” không chứng minh L3 đã được đọc?
4. Nếu chỉ khôi phục L2 và net thành0, có được phát hành C18 không?
5. Một request BW hoặc refresh SAC báo thành công có thay kiểm chứng độ đầy đủ nghiệp vụ không?
6. Pause flow có tự đóng mọi đường report/export của dữ liệu đã sao chép không?
7. Bản công bố cũ cùng kỳ nhưng khác biên được dùng trong những điều kiện nào?
8. Những bằng chứng nào phải có để chuyển từ PASS fixture sang phê duyệt runtime?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án sáu bài thực hành</summary>

**Bài 1.** A:1/1, net120, A120/B0; thiếuK2/K3/K4 nên FAIL C18. B:2/2, net0, A0/B0; thiếuK3/K4 nên chưa công bố. C:4/4, net120, A0/B120, dương240/âm−120; chỉ qua phần số liệu khi đúng field, biên và đầy đủ nguồn. C còn phải được cố định phiên, chứng minh continuity/applied phù hợp tuyến, thử quyền/report/export, manifest và người xác nhận theo contract. Màu job không đổi các kết luận ấy.

**Bài 2.** X:6 dòng/4 khóa, dương360/âm−240/net120, A0/B120. So multiplicity từng khóa hoặc physical count so distinct bắt lỗi; cần sửa nguyên nhân nhân dòng rồi retest, không chia tổng. Y:4/4, dương240/âm−120/net120, A0/B120 nhưng K3 delta+5 và K4 delta−5. So amount từng khóa bắt lỗi. GWT mẫu: Given oracle C18 bốn khóa/field đã giữ; When nhận ứng viên và giao lại cùng phạm vi; Then từng khóa một bản, amount120/−120/75/45 và diff field rỗng; FAIL nếu count6 hoặc K3=80 dù net120.

**Bài 3.** Khi chưa biết commit, HOLD trạng thái áp dụng và giữ bằng chứng received/attempt/đích; không suy đã ghi hoặc chưa ghi từ timeout. Với giả định đã xác minh K3 commit, hiện có ba khóa, dương195/âm−120/net75, A0/B75. Append K3/K4 tạo5 dòng/4 khóa, dương315/âm−120/net195, A0/B195. Retest đúng xác minh K3 rồi tiếp tục theo semantics được hỗ trợ, về K1–K4 đúng một bản, K3=75/K4=45, dương240/âm−120/net120; replay không đổi. Chỉ nâng mốc hoàn tất sau đối chiếu; giữ attempt lỗi và retest.

**Bài 4.** Q0 chưa được nhận làm số C18 nên không phải last good. Nhãn mới và banner không tạo completeness, cũng không bảo vệ export. Cần ngăn người dùng hiểu Q0 là số chính thức, trình bày chưa có dữ liệu đã nghiệm thu cho phạm vi C18 và mốc/lý do phù hợp chính sách; giữ Q0/nhật ký/rule/bằng chứng thiếu khóa để xử lý. Không trả0 thay cho trạng thái thiếu. Với ca riêng có C17 thật sự được duyệt, chỉ phục vụ theo phê duyệt stale và đúng nhãn C17, không khẳng định đủC18; nếu sản phẩm bắt buộc C18 thì giữ trạng thái chưa có số cho yêu cầu ấy.

**Bài 5.** G5 FAIL do export U-A lộB; G6 chưa mở. Ca U-0 BLOCKED kiểm quyền vì lỗi kết nối, không PASS deny. Kiểm identity, model/view/DAC hoặc quyền tương ứng, export và các bản sao/đường truy cập được cấp. Retest: U-A chỉ `(S1,A,2026,61001,10)`120 và `(S1,A,2026,61002,10)`−120, count2/net0; U-B chỉB/62001+75 vàB/62002+45, count2/net120; U-AB4/net120; U-0 bị từ chối theo chính sách khi dịch vụ hoạt động. B120 không cho phép suy quyềnA hoặc toàn hệ thống.

**Bài 6.** CandidateId giữ nguyên nhưng trạng thái đã đổi, bằng chứng cũ không còn gắn chắc vào dữ liệu đang phục vụ. Count/net không bắt được K3+5/K4−5. Tạo bản dựng bất biến hoặc cơ chế phiên nhất quán tương đương đã kiểm chứng; ràng buộc quyết định với contract, biên, mapping, quyền, định danh phiên và bằng chứng thực. Thay đổi phải tạo ứng viên/đánh giá mới, không tái dùng chữ ký. Kết luận mẫu: “PASS phép tính/thiết kế cổng cho phiên fixture C18 đã lưu, đủ bốn khóa và field chuẩn; chưa chứng nhận dữ liệu sau import, cơ chế chọn phiên, quyền hoặc continuity runtime khi chưa có actual. Giữ công bố mới cho tới retest đúng phiên và phê duyệt có thẩm quyền.”

</details>

<details>
<summary>Đáp án tám câu tự kiểm tra</summary>

1. Cách ly dòng giữ riêng lỗi đã nhận diện; cách ly ứng viên chặn kết quả toàn phạm vi chưa được chấp nhận, kể cả thiếu dòng chưa từng tới bảng lỗi.
2. Q0 chỉK1, sai A/B và thiếu ba khóa; Q2 có đủ bốn khóa/field, đúng dấu và công ty. Net không mô tả tập chứng từ.
3. Lượt chưa chạy không tạo error record; filter sai có thể loại dòng hợp lệ mà job không gặp exception. Phải so với oracle và nhật ký/phạm vi nguồn.
4. Không. Q1 đủA nhưng thiếuB, còn hai khóa, net0. Hợp đồng bài yêu cầu A+B tới18:00.
5. Không. Hành vi theo cấu hình có thể cho phép phần hợp lệ hoặc phần import không đầy đủ. Kiểm native status, actual bị loại và độ đầy đủ của contract riêng.
6. Không. Dữ liệu đã sao chép, model hoặc export có thể vẫn đọc được. Hàng rào consumption và điều khiển tiến trình là hai việc khác nhau.
7. Chỉ khi thật sự đã được nghiệm thu cho biên cũ và chính sách cho phép tiếp tục phục vụ, nhãn/giới hạn trung thực, quyền đúng; không giả là đủ biên mới hoặc cộng hai phiên.
8. Tuyến/source/release/consumer/mode được hỗ trợ; bằng chứng nguồn cùng biên, run/request và durable applied phù hợp; oracle/diff từng khóa–field–nhóm, replay, quyền qua các đường tiêu thụ, phiên manifest, actual sau công bố và người xác nhận. Không tự bịa log/checksum/checkpoint từ dữ liệu mô phỏng.

</details>

## Checklist nghiệm thu cách ly và công bố

- [ ] Phạm vi công bố, mốc nguồn, công thức và đơn vị đã được chốt bằng contract.
- [ ] CandidateId/phiên dữ liệu đang kiểm được xác định và không âm thầm đổi giữa các phép thử.
- [ ] Trạng thái kỹ thuật được giữ riêng kết luận dữ liệu và trạng thái công bố.
- [ ] Lượt chưa chạy, chưa xác minh và đọc0 thực sự được phân biệt.
- [ ] Khóa rỗng/trùng/thiếu/thừa và field quan trọng được đối chiếu hai phía.
- [ ] Tổng theo công ty, dấu và mã tiền khớp; net không thay bằng chứng chi tiết.
- [ ] K2 âm và K1 gốc cùng được giữ theo định nghĩa DT-06.
- [ ] SửaL2 chưa được coi là hoàn tấtC18 nếu L3 còn thiếu.
- [ ] Quyết định FAIL/HOLD có lý do, chủ xử lý và bằng chứng đúng quyền.
- [ ] Ứng viên lỗi không lọt qua report, truy ngược, export hoặc bản sao khác.
- [ ] Cách tiếp tục thu nhận/tạm ngừng giữ được thay đổi và có kiểm retention.
- [ ] Attempt lỗi, rule cũ/mới và retest liên kết được, không ghi đè lịch sử.
- [ ] Replay không đổi bốn khóa và từng amount; raw giao lại không bị cộng như nghiệp vụ mới.
- [ ] U-A/U-B/U-AB/U-0 được kiểm theo contract, không dùng admin thay người xem.
- [ ] Chưa có phiên được chấp nhận được biểu diễn là chưa có số, không tự lấp0.
- [ ] Phiên cũ được giữ chỉ khi có phê duyệt/phạm vi/nhãn đúng; không giả mốc mới.
- [ ] Manifest chọn duy nhất một phiên phù hợp mỗi ScopeId và được kiểm ở downstream.
- [ ] Kết luận tách PASS fixture khỏi runtime chưa thử; công bố thật cần người có thẩm quyền xác nhận.

## Tài liệu tham khảo

Các nguồn sau xác minh hành vi sản phẩm; contract, trạng thái logic, bảng `EDU_*`, mã candidate, số kiểm soát và bộ ca DT-06 là thiết kế học tập. Cần chọn đúng edition/release và cấu hình hiện hành trước khi áp dụng. Khi SAP Help không hiển thị nội dung trực tiếp, có thể đối chiếu bản tài liệu tương ứng trong kho SAP-docs chính thức; không dùng tên trang làm bằng chứng cho một khả năng chưa đọc được.

1. [SAP Datasphere — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html), [bản SAP-docs chính thức](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): trạng thái, số đo và chi tiết lần chạy.
2. [SAP Datasphere — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html), [bản SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md): load mode và run settings theo khả năng nguồn/đích.
3. [SAP Datasphere — Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): lịch, pause/resume và các giới hạn thao tác của run.
4. [SAP BW/4HANA — Options for Error Handling, tài liệu 2021](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/ff7b7fa599914d1db40804eaedb86084.html?version=2021.00): quan hệ cấu hình DTP, trạng thái request, error stack và dữ liệu sẵn sàng báo cáo.
5. [SAP Analytics Cloud — About the Modeler](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/c319ef34cf3147f489a7fc099f10765e.html): Data Management và các trạng thái import/refresh, gồm refresh một phần có dòng bị từ chối.
6. [SAP Analytics Cloud — Update and Schedule Models](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/6aa6a99d4eb5467896c4fd47bc9c7642.html): theo dõi job, chi tiết lỗi/cảnh báo và dòng bị từ chối khi có.
7. [SAP Datasphere — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a032e51c730147c7a1fcac125b4cfe14.html): thiết kế bảo vệ dữ liệu và giới hạn quyền theo đối tượng/đường sử dụng.
8. [SAP Datasphere — Viewing Object Data](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/b338e4aa7e7e494eb68c383720ebfd3a.html): quyền preview, View as User và phạm vi mô phỏng quyền cần phân biệt với consumption thực tế.
