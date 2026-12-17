# Đối chiếu tổng tiền và lượng cùng tiền tệ, đơn vị

> **Trọng tâm bài học:** đối chiếu tiền và lượng bằng cùng định nghĩa, tập chứng từ, biên dữ liệu và đơn vị trước khi kết luận một lượt nạp đã đúng. **Nguyên tắc cốt lõi:** không cộng các số chỉ vì chúng nằm cùng cột; một tổng ròng khớp có thể che sai công ty, mất dòng âm, đổi đơn vị hoặc thiếu dữ liệu chưa được quy đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết hợp đồng đối soát cho từng measure, giữ cặp số tiền–mã tiền và lượng–đơn vị cùng căn cứ nghiệp vụ.
2. Tính bộ số kiểm soát gồm tổng dương, tổng âm, tổng ròng, số dòng, tập khóa và subtotal theo công ty.
3. Phân biệt chuẩn hóa cách lưu/hiển thị với quy đổi tiền hoặc đơn vị thực sự.
4. Phát hiện sai lệch bù trừ, nhân dòng, thiếu mã đơn vị, thiếu hệ số và khác thứ tự làm tròn.
5. Lập hồ sơ nghiệm thu có nhánh lỗi, chạy lại và thử quyền, không dùng kết quả fixture thay bằng chứng runtime SAP.

## 1. Tổng tiền là một bằng chứng, không phải toàn bộ kết luận

### 1.1. Đọc câu “nguồn và đích đều là 120” như thế nào?

Người vận hành nhìn thấy tổng doanh thu nguồn bằng 120, tổng đích cũng bằng 120. Nếu dừng ở đó, một lỗi lọc bản đảo và một lượt nạp bị bỏ qua có thể cùng biến mất khỏi cuộc trao đổi. Công ty A bị ghi thừa 120, công ty B bị thiếu 120; hai sai lệch triệt tiêu ở cấp tổng, nhưng hai đơn vị đang nhận báo cáo sai.

Cũng có trường hợp hai cột đều mang nhãn “số lượng”, một bên là thùng còn bên kia là chiếc. Số 10 bằng số 10 không chứng minh cùng lượng hàng. Ngược lại, 2 thùng và 24 chiếc có thể mô tả cùng lượng của một vật tư có quy cách 12 chiếc/thùng. Phép so sánh phải được đặt sau khi chốt căn cứ và quy tắc chuyển đổi.

Bài này tập trung vào đối soát kết quả một lượt nạp trong chuỗi SAP. Việc chọn connector, vận hành hàng đợi hoặc thiết kế toàn bộ kho dữ liệu không được thay thế cho câu hỏi cụ thể: **tập dòng nào, với measure nào, đã tạo ra từng số kiểm soát của nguồn và đích?**

### 1.2. Ba mức kết luận cần giữ riêng

| Mức kiểm chứng | Điều đã chứng minh | Điều chưa thể suy ra |
|---|---|---|
| Số học của fixture | Tính được oracle từ dữ liệu học tập tự chứa | Đã đọc đúng CDS hoặc đã chạy pipeline SAP |
| Đối chiếu dữ liệu một phiên | Khóa, field và tổng của hai tập cùng hợp đồng khớp | Mọi lần nạp sau, mọi kiểu thay đổi và mọi quyền đều đúng |
| Nghiệm thu tuyến thật | Có bằng chứng nguồn–đích–consumer, biên, quyền và các ca đã thử | Mọi phạm vi ngoài hợp đồng hoặc mức tải chưa thử đều được bảo đảm |

Một phiếu tốt có thể ghi “PASS đối chiếu fixture; NOT_TESTED runtime”. Đây là hai thông tin bổ sung nhau, không phải một cách làm giảm tiêu chuẩn. Ngược lại, ghi “đã nghiệm thu SAP” chỉ từ phép cộng bốn dòng giả lập là một kết luận không có bằng chứng.

### 1.3. Đơn vị đo không chỉ là hậu tố của con số

Một giá trị tiền nên được đọc cùng ít nhất: tên measure, vai trò tiền, mã tiền, scale, dấu, hạt dữ liệu và phạm vi. Một giá trị lượng cần thêm đại lượng đang đo và, khi cần, vật tư/quy cách. Cùng `EA` chưa đủ để cộng số tồn cuối ngày với số giao trong ngày; cùng `USD` chưa đủ để cộng doanh thu ghi sổ với số quản trị tính lại từ một chính sách tỷ giá khác.

**Không có tổng chung hợp lệ giữa tiền và lượng.** Cũng không có một phép cộng trực tiếp giữa EUR và USD, giữa kg và chiếc hoặc giữa “triệu VND” và “VND” khi chưa chuẩn hóa scale. Định dạng đẹp trong báo cáo không sửa được các khác biệt ấy.

## 2. Chốt hợp đồng đo lường trước khi chạy SUM

### 2.1. Phiếu đối soát tối thiểu

| Thành phần | Nội dung phải ghi | Ví dụ hoặc câu hỏi kiểm tra |
|---|---|---|
| Chỉ tiêu | Tên và phiên bản định nghĩa | Tổng giá trị có dấu của dòng doanh thu theo ngày hạch toán |
| Nguồn và đích | Object, đường đọc, model/query và phiên dữ liệu | Đúng nguồn được phép dùng và cùng bản chứng cứ |
| Hạt và khóa | Một dòng đại diện cho điều gì | Khóa dòng chứng từ khác khóa header và khác ID của lần giao nhận |
| Phạm vi | Hệ thống, công ty, sổ, kỳ, trạng thái | Không lẫn phát sinh đã ghi sổ với dữ liệu nháp |
| Biên dữ liệu | Snapshot/biên nguồn và điểm đã áp dụng | Giờ mở báo cáo không tự là mốc dữ liệu nguồn |
| Vai trò tiền | Tiền chứng từ, tiền công ty, tiền tập đoàn hoặc tiền quy đổi | Không chọn cột cùng tên gần giống để thay cho cột đã ký |
| Mã tiền và scale | Currency và số lưu/đơn vị hiển thị | 120 triệu VND khác số thô 120 VND |
| Vai trò lượng | Giao, trả, tồn, kế hoạch hoặc một đại lượng khác | Không coi mọi quantity của chứng từ là lượng bán |
| Unit và quy cách | Đơn vị nguồn, đích, vật tư, quan hệ hiệu lực | BOX của hai vật tư có thể khác số EA |
| Dấu và công thức | Dấu đã nằm trong amount/quantity hay còn phải suy từ field khác | Không đổi dấu bản đảo lần thứ hai |
| Tổng hợp | SUM, snapshot cuối kỳ, tỷ lệ sau tổng hợp hoặc phép khác | Không SUM một tỷ lệ hoặc tồn qua nhiều ngày chỉ vì là số |
| Ngoại lệ | Null, thiếu unit/rate, khóa lỗi, thiếu đoạn nạp | Chặn kết luận đầy đủ; giữ số phần hợp lệ riêng nếu cần chẩn đoán |
| Quyền | Danh tính và phạm vi của phép đọc | Không lấy kết quả admin làm oracle cho người chỉ xem A |
| Làm tròn | Kiểu số, scale tính, hạt và thời điểm làm tròn | Làm tròn dòng khác làm tròn tổng |
| Chấp nhận | Oracle và người xác nhận | Tập khóa, field, các tổng và ca chạy lại phải đạt cùng lúc |

Các tên mã contract trong bài là tên học tập. Chúng không phải bảng, API, role hoặc trạng thái chuẩn SAP có sẵn.

### 2.2. Giữ nguyên cặp amount–currency và quantity–unit

Tại lớp CDS, amount/quantity không nên bị xem như số không đơn vị. Tài liệu ABAP CDS mô tả liên kết amount với currency key và quantity với unit key; semantic annotation giúp biểu diễn liên kết đó. Cần đọc đúng metadata của entity/release đang dùng, rồi kiểm tra liên kết còn nguyên ở lớp chọn cột, view bọc, xuất dữ liệu và consumer. [CDS amount field](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-amount-field?locale=en-US&state=PRODUCTION&version=classic_2025), [CDS quantity field](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-quantity-field?locale=en-US&state=PRODUCTION&version=classic_2025).

Ví dụ ký hiệu dưới đây chỉ minh họa ý định semantic, không phải source hoàn chỉnh để activate:

```abap
@Semantics.amount.currencyCode: 'CurrencyCode'
SignedAmount,
CurrencyCode,

@Semantics.quantity.unitOfMeasure: 'QuantityUnit'
SignedQuantity,
QuantityUnit
```

Cần kiểm thêm nguồn của dấu, vai trò của từng amount, scale khi truyền và hành vi của analytical engine. Có annotation không tự chứng minh join không nhân dòng hoặc mọi consumer thực thi cùng phép tổng hợp. [Semantics Annotations](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/fbcd3a59a94148f6adad80b9c97304ff.html?locale=en-US&state=PRODUCTION&version=202110.002).

### 2.3. Scale hiển thị, scale truyền nhận và quy đổi là ba việc

- **Scale hiển thị:** 120.000.000 VND được hiển thị là 120 triệu VND. Ý nghĩa tiền chưa đổi.
- **Cách biểu diễn truyền nhận:** giá trị có thể đã ở định dạng bên ngoài hoặc còn phụ thuộc quy tắc decimal của tuyến. Phải xác minh trước khi dùng thêm một thao tác shift.
- **Quy đổi:** tính một measure mới từ amount nguồn theo loại/ngày/phiên tỷ giá, hoặc chuyển quantity theo quan hệ đơn vị có thẩm quyền.

Không áp công thức chia/nhân 100 cho mọi tiền tệ hoặc đoán quy tắc từ việc dữ liệu mẫu đang khớp. Không áp shift lần nữa nếu tuyến đã chuẩn hóa. Giữ mẫu dữ liệu gốc được phép xem, metadata, mapping và kết quả sau từng bước để tìm đúng tầng gây sai.

Trong DT-06, đề đã cho **triệu đồng**, cùng VND và không quy đổi tỷ giá. Bài dùng số 120 theo scale triệu VND khi tính tay; trong truy vấn minh họa có thể chọn lưu chuẩn 120.000.000 VND. Hai cách phải ghi rõ, không trộn lẫn trong một phép đối chiếu.

### 2.4. Null, số 0 và không có dòng

Đây là ba trạng thái khác nhau:

1. Có hai dòng +120 và −120: net bằng 0, nhưng có lịch sử nghiệp vụ.
2. Có một dòng amount bằng 0 hợp lệ: count một dòng, net 0.
3. Không có dòng trong phạm vi hợp lệ: count 0, không được mô tả thành hai dòng bù trừ.

Ngoài ra còn thiếu quyền, lỗi truy vấn, thiếu amount hoặc chưa tải đến. Chúng không phải các cách viết khác của số 0. Tài liệu aggregate của CDS nêu cách các phép tổng hợp xử lý null; vì vậy một số SUM trả được không chứng minh mọi dòng đều có amount hợp lệ. Đếm dòng lỗi và mức độ đầy đủ phải đi cùng tổng. [CDS View Entity, aggr_expr](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/ABENCDS_AGGREGATE_FUNCTIONS_V2.html).

Nếu một trong bốn dòng DT-06 thiếu amount, phải giữ khóa đó trong báo cáo lỗi và chặn chứng nhận tổng đầy đủ. Không dùng `COALESCE(amount,0)` để biến mất điều kiện chưa biết. Chỉ có thể dùng 0 cho **khoảng đóng góp của một nhóm thực sự vắng mặt** trong phép tính delta chẩn đoán, sau khi vẫn giữ cờ hiện diện và count riêng.

### 2.5. Bộ số kiểm soát theo nhóm

Với một nhóm có cùng contract, tiền tệ/đơn vị và biên:

```text
N_physical = số dòng vật lý
N_key      = số khóa nghiệp vụ phân biệt
N_null     = số dòng thiếu giá trị hoặc đơn vị bắt buộc
P          = tổng các giá trị dương
M          = tổng các giá trị âm, giữ nguyên dấu âm
Z          = số dòng có giá trị bằng 0
Net        = P + M
Delta      = giá trị đích - giá trị nguồn
```

`M` không phải trị tuyệt đối của số âm. Nếu cần thêm một chỉ tiêu độ lớn âm thì đặt tên riêng `AbsNegative`, không đổi nghĩa cột M giữa các bảng. Với bản đảo −120 của DT-06, M bằng −120 và `AbsNegative` bằng 120.

Bộ này cần tính theo nhóm công ty và mã tiền, sau đó xuống khóa. Với lượng, nhóm còn cần giữ đại lượng/vật tư hoặc phạm vi tương thích. Không chỉ so `Net`. Ngay cả khi P/M/count đều khớp, hai field theo khóa vẫn có thể bị đổi chéo, nên kiểm soát tổng không thay phép so field.

## 3. Ví dụ hoàn chỉnh: DT-06, tổng 120 nhưng hai công ty đều sai

### 3.1. Dữ kiện kiểm soát tự chứa

Kỳ 06/2026, sổ 0L, hệ thống S1, múi giờ Việt Nam, đơn vị **triệu VND**. Tất cả bốn dòng đã ghi sổ. Không có thuế hoặc chuyển đổi tỷ giá. Measure là tổng giá trị có dấu của dòng doanh thu theo ngày hạch toán; dấu âm bản đảo đã nằm trong amount. Khóa gồm hệ thống, công ty, năm tài chính 2026, số chứng từ và dòng.

| Khóa học tập | Công ty | Chứng từ/dòng | Giờ ghi sổ 30/06 | Tham chiếu | Amount, triệu VND | Lượt dự kiến |
|---|---|---|---|---|---:|---|
| K1 | A | 61001/10 | 16:20 | INV-A | +120 | L1 |
| K2 | A | 61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| K3 | B | 62001/10 | 17:40 | INV-B | +75 | L3 |
| K4 | B | 62002/10 | 17:50 | INV-B2 | +45 | L3 |

K1–K4 chỉ là bí danh ngắn của **toàn bộ tuple khóa**, không phải thay khóa thật bằng số thứ tự dòng. Sổ 0L nằm trong phạm vi contract; không tự mở rộng sang sổ khác. Kỳ 06/2026 ở đây là dữ kiện của tình huống; không tự suy mọi fiscal variant trong SAP đều có kỳ tài chính 006 tương ứng tháng 6.

L1 chốt đến hết 17:00. L2 đọc sau 17:00 đến hết 17:30 nhưng loại nhầm dòng âm. L3 đọc sau 17:30 đến hết 18:00 bị bỏ qua khi tác vụ dừng. Mốc đối chiếu là 18:00. Các khoảng giờ này mô tả nhật ký thử, **không thay cơ chế delta thực của một nguồn SAP**. Trước sửa, đích chỉ có K1.

DT-06 **không cung cấp lượng hoặc unit của lượng**. Phiếu của tình huống phải ghi `QuantityCheck=NOT_PROVIDED`, không bịa 120 chiếc hoặc lấy số tiền chia một đơn giá tự chọn. Phần 4 dùng bộ lượng độc lập để học cách đối soát, không thêm quantity vào bốn dòng doanh thu này.

### 3.2. Tính oracle và chỉ ra sai lệch bù trừ

```text
Nguồn A:  +120 - 120 =   0
Nguồn B:   +75 +  45 = 120
Nguồn AB:                120
Nguồn dương: 120 + 75 + 45 = 240
Nguồn âm:                  -120
Nguồn net:             240 - 120 = 120
```

| Phạm vi | Nguồn: dòng/khóa | P nguồn | M nguồn | Net nguồn | Đích trước: dòng/khóa | P đích | M đích | Net đích | Delta net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 2/2 | 120 | −120 | 0 | 1/1 | 120 | 0 | 120 | +120 |
| B | 2/2 | 120 | 0 | 120 | 0/0 | 0 | 0 | 0 | −120 |
| Tổng | 4/4 | 240 | −120 | 120 | 1/1 | 120 | 0 | 120 | 0 |

Các số 0 của đích B trong bảng là **đóng góp chẩn đoán của tập rỗng**, không mô tả rằng đã nhận hai dòng B có amount 0. Count 0 và danh sách khóa thiếu phải hiển thị cùng nhau.

Bảng chênh theo khóa trước sửa có K2, K3, K4 bị thiếu. Có thể biểu diễn đóng góp thiếu tương ứng +120, −75, −45 theo quy ước đích trừ nguồn; tổng ba delta bằng 0. Đây là lý do phải giữ **danh sách thiếu**, không chỉ một cột SUM(delta).

### 3.3. Trạng thái sau mỗi bước phục hồi

Sửa điều kiện loại âm và phục hồi L2/L3 theo cơ chế được nguồn hỗ trợ. Nạp đúng ba dòng thiếu, không nhập một dòng bù số tổng. Giữ nhật ký từng lượt, version quy tắc và số dòng thực nạp.

| Trạng thái độc lập trong tiến trình đúng | Khóa hiện trạng | A | B | Net | P/M | Quyết định |
|---|---|---:|---:|---:|---|---|
| D0, trước sửa | K1 | 120 | 0 | 120 | 120/0 | FAIL completeness tại 18:00 |
| D1, sau khôi phục L2 | K1,K2 | 0 | 0 | 0 | 120/−120 | Chưa công bố; L3 còn thiếu |
| D2, sau khôi phục đủ L3 | K1,K2,K3,K4 | 0 | 120 | 120 | 240/−120 | PASS số học, cần các cổng còn lại |
| D3, giao lại cùng phạm vi đúng semantics | Vẫn K1–K4, mỗi khóa một dòng | 0 | 120 | 120 | 240/−120 | PASS replay trong phạm vi thử |

Nếu chỉ làm L2 rồi tuyên bố sửa xong vì A đã bằng 0, tổng hiện tại là 0 và B vẫn thiếu 120. Nếu chỉ làm L3 mà chưa sửa L2, đích K1/K3/K4 có net 240, A vẫn thừa 120. Hai phần phục hồi là hai nguyên nhân cần kiểm chứng riêng.

Một raw log có nhiều lần giao cùng K3 có thể là bằng chứng retry hợp lệ; bảng hiện trạng phải theo contract đã chọn. Không cộng mọi hàng log thành doanh thu. Nếu sau D2 append L3 thêm một lần, hiện trạng sai có sáu dòng vật lý/bốn khóa, B240, net 240, P360/M−120.

### 3.4. Bốn quyết định thiết kế và phản ví dụ

1. **Giữ amount có dấu, không suy lại dấu từ tên “đảo”.** Nếu đổi −120 thành +120 lần nữa, A thành 240, toàn bộ thành 360; sai cả khi đủ bốn khóa.
2. **So theo công ty và tập khóa trước khi ký tổng.** D0 có net đúng 120 nhưng A/B đều sai; total-only không có năng lực phát hiện lỗi gốc.
3. **Giữ scale chuẩn và scale hiển thị tách nhau.** Nguồn dùng triệu VND, đích dùng VND phải đổi về cùng scale để tính delta. Chỉ đổi nhãn trên số 120 không tạo ra 120.000.000 VND.
4. **Giữ số tiền và trạng thái lượng riêng.** Không có quantity trong DT-06; gán quantity 0 sẽ biến thiếu dữ kiện thành một phép nghiệm thu giả. Mini fixture lượng không được nhập vào tổng DT-06.

### 3.5. Phiếu bàn giao đầu-cuối

Phiếu mẫu `AMOUNT-UOM-DT06/C18` giữ contract, bốn tuple khóa, oracle theo công ty/dấu, ledger các lượt L1–L3 và mapping scale. Các quan sát sau là **giả lập để chỉ cách quyết định**, không phải log SAP đã chạy.

| Cổng | Given — điều kiện | When — thao tác | Then — quan sát mẫu và quyết định |
|---|---|---|---|
| G1, định nghĩa | Cùng S1/0L/kỳ 06/2026/C18, amount có dấu/triệu VND | Đọc metadata và hợp đồng | Đúng measure và mã tiền; quantity NOT_PROVIDED, chưa ký phần lượng |
| G2, đủ nguồn | Oracle K1–K4 | Tính theo khóa/công ty/dấu | 4/4, A0/B120, P240/M−120/net 120; PASS fixture |
| G3, đối chiếu trước sửa | D0 chỉ K1 | So cùng C18 | Tổng net bằng nhau nhưng thiếu K2/K3/K4; FAIL, không phát hành |
| G4, phục hồi L2 | Quy tắc bỏ âm đã sửa tại tầng gây lỗi | Nạp lại phần được phép và kiểm K2 | K2−120 có đúng một bản; A0, AB0; HOLD vì L3 còn thiếu |
| G5, phục hồi L3 | D1 đã có K1/K2 | Khôi phục K3/K4 tới C18 | Đúng bốn khóa, A0/B120 và P/M chuẩn; PASS số fixture sau sửa |
| G6, replay | D2 đã đúng, cùng phạm vi/version | Giao lại L2/L3 theo semantics đã kiểm | Vẫn bốn dòng/khóa, amount từng khóa không đổi; không có bản K3 thứ hai |
| G7, quyền/tiêu thụ | Các danh tính U-A/U-B/U-AB/U-0 | Mở tổng, drill-down và export | Kết quả đúng phần 7.2; không lấy tài khoản rộng quyền ký thay |
| G8, ký có phạm vi | Các cổng liên quan có actual đúng | Ghi quyết định và phiên công bố | Chỉ ký C18/measure/phạm vi đã thử; runtime, continuity và hiệu năng chưa chạy ghi NOT_TESTED |

**Nhánh ngoại lệ:** nếu L3 timeout sau khi K3 đã commit, đích có K1/K2/K3, net 75. Không coi timeout là chưa ghi gì. Kiểm điểm durable và semantics của tuyến trước khi tiếp tục; retest phải về đúng K1–K4/net 120. Append lại K3 và K4 sau trạng thái ba khóa sẽ tạo năm dòng vật lý/bốn khóa, net 195; cần giữ quan sát thất bại này để chứng minh cách retry đã được sửa, không chỉ sửa số hiển thị.

Người phụ trách nghiệp vụ xác nhận công thức và số theo công ty. Phát triển bàn giao khóa, mapping và quy ước dấu. Phân tích giữ oracle, diff và thử quyền. Vận hành giữ điểm dừng, chạy bù, lịch tiếp theo và thời điểm công bố lại. Đây là trách nhiệm của tình huống, không phải tên role SAP mặc định.

## 4. Đối soát lượng: chuẩn hóa đơn vị mà không bịa dữ kiện DT-06

### 4.1. Bộ lượng QTY-01 độc lập

Bộ này **không gắn vào K1–K4, không phải số lượng của DT-06**. Nó chỉ kiểm chứng measure “lượng giao có dấu” của một phiên học tập riêng. M-A và M-B đếm chiếc, M-C đo khối lượng; dấu trả hàng đã nằm trong quantity. Quy cách cố định V1 của mẫu: M-A 1 BOX=12 EA, M-B 1 BOX=24 EA, M-C 1000 G=1 KG. Đây là dữ kiện giả lập, không phải master của hệ SAP thật. Giả sử nửa BOX của M-A là lượng hợp lệ và cho ra nguyên 6 EA.

| Dòng | Vật tư | Quantity nguồn | Unit nguồn | Quan hệ V1 | Quantity chuẩn | Unit chuẩn |
|---|---|---:|---|---|---:|---|
| Q01 | M-A | +2 | BOX | ×12 | +24 | EA |
| Q02 | M-A | −0,5 | BOX | ×12 | −6 | EA |
| Q03 | M-A | +5 | EA | Identity | +5 | EA |
| Q04 | M-B | +1 | BOX | ×24 | +24 | EA |
| Q05 | M-B | −4 | EA | Identity | −4 | EA |
| Q06 | M-C | +2 | KG | Identity | +2 | KG |
| Q07 | M-C | +500 | G | ÷ 1000 | +0,5 | KG |

Không cộng cả cột quantity nguồn thành 505,5 rồi gắn một unit. Riêng Q01–Q05 có tổng số thuần 3,5 nhưng đó là phép cộng BOX với EA, không có nghĩa “3,5 chiếc”. Sau chuẩn hóa, M-A=23 EA, M-B=20 EA; nếu contract cho phép tổng lượng chiếc hai vật tư thì có 43 EA. Giữ subtotal vật tư để không che sai quy cách. M-C=2,5 KG và phải ở nhóm riêng, không tạo tổng 45,5 giữa EA/KG.

### 4.2. Oracle lượng và ca lỗi độc lập

| Phạm vi QTY-01/V1 | Khóa | Tổng dương | Tổng âm | Tổng ròng | Đơn vị |
|---|---:|---:|---:|---:|---|
| M-A | 3 | 29 | −6 | 23 | EA |
| M-B | 2 | 24 | −4 | 20 | EA |
| Toàn nhóm đếm chiếc | 5 | 53 | −10 | 43 | EA |
| M-C | 2 | 2,5 | 0 | 2,5 | KG |

Mỗi ca dưới đây bắt đầu lại từ bảng chuẩn, không cộng delta của các ca:

- Dùng hệ số 12 chung cho M-B: Q04 thành 12 EA, M-B8 EA, nhóm EA 31 thay 43. Lỗi thuộc master lookup/mapping, không phải làm tròn.
- Join Q01 với hai dòng quy cách cùng hiệu lực: cộng thêm 24 EA, nhóm EA 67; count vật lý tăng. Không chia tổng cho 2 để “chữa”.
- Bỏ quantity âm: nhóm EA 53 thay 43; mất Q02/Q05. Không gọi đây là lỗi số âm của chart nếu dữ liệu đã bị lọc trước đó.
- Thiếu hệ số của Q04: phần tính được là 19 EA, gồm M-A23 và Q05−4; một dòng lỗi. Không công bố 19 như tổng đủ năm dòng hoặc ngầm loại Q04.
- Thiếu unit của Q07: không suy từ số 500 rằng đó là G. Chặn phần lượng bắt buộc, giữ khóa để xử lý; không đoán KG vì các dòng bên cạnh dùng KG.

Hệ số đóng gói phụ thuộc vật tư không thể mặc định được giải quyết bằng một quy tắc đo lường chung. Chọn nguồn quan hệ có thẩm quyền, chiều tử/mẫu, hiệu lực, khóa lookup và chính sách lượng lẻ. Không suy BOX=12 chỉ từ một tài liệu giới thiệu tính năng chuyển đổi unit. Tài liệu Datasphere mô tả conversion measure cho unit và điều kiện liên quan; kiểm khả năng tương ứng nguồn/đích trước khi áp dụng vào loại đơn vị thực tế. [Create a Conversion Measure for Units](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/965ce56c835b4e4aaf8712c106d91719.html?locale=en-US&state=PRODUCTION&version=cloud).

**Chính sách xử lý lỗi chuyển đổi là một phần của contract.** Datasphere cho phép chọn ba hành vi dưới đây; phải kiểm lựa chọn thực tế thay vì mặc định mọi lỗi đều làm truy vấn dừng. [Chính sách chuyển đổi đơn vị](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/965ce56c835b4e4aaf8712c106d91719.html?locale=en-US&state=PRODUCTION&version=cloud).

| Lựa chọn trong tài liệu | Bằng chứng cần giữ | Cổng nghiệm thu |
|---|---|---|
| Set to null | Khóa lỗi, giá trị/unit gốc và trạng thái chuyển đổi; không thay null bằng 0 | Tổng phần hợp lệ chưa chứng minh đủ phạm vi |
| Fail on error | Lỗi truy vấn và phạm vi chưa tính được; không tự ghi một tổng quan sát | Chưa có kết quả tổng đầy đủ để ký |
| Keep unconverted | Giá trị còn nguyên, unit gốc và trạng thái chưa chuyển đổi | Không gắn unit đích hoặc cộng vào nhóm đã chuyển đổi |

Ca độc lập: Q07 vẫn có giá trị 500 G nhưng thiếu dữ liệu chuyển đổi G→KG. Nếu giữ nguyên giá trị khi lỗi, 500 vẫn là G, không phải 500 KG; không cộng với Q06 thành 502 KG. Sửa dữ liệu chuyển đổi được phê duyệt rồi thử lại: Q07=0,5 KG, nhóm M-C có hai khóa/net 2,5 KG; xuất tệp vẫn có unit và không còn khóa lỗi. Ca này khác ca Q07 thiếu unit ở trên, không suy ngược unit từ số 500.

### 4.3. Khi số lượng không cộng được dù cùng unit

Không cộng kế hoạch 100 EA với giao thực tế 80 EA thành “tổng 180”. Không cộng tồn 10 EA ở cuối ngày 1 và 12 EA ở cuối ngày 2 để nói cuối ngày 2 có 22. Không cộng 10 EA của bộ sản phẩm với 10 EA của linh kiện đã nằm trong bộ để nói có 20 sản phẩm, trừ khi measure được định nghĩa đúng như vậy.

Lượng cần cặp unit, nhưng còn cần ngữ nghĩa và hạt. Khi quantity được bổ sung sau này cho DT-06, trước tiên xác định nó đến từ đâu: dòng doanh thu có nhất thiết cùng hạt với dòng giao hàng không? Một invoice item nối nhiều delivery item có thể nhân amount. Cần đối soát hai measure ở hạt phù hợp rồi mới kết hợp, không kéo quantity vào và SUM lại tiền gốc một cách cơ học.

## 5. Tiền khác mã và quy tắc làm tròn

### 5.1. Bộ FX-01 độc lập, không quy đổi DT-06

FX-01 chỉ minh họa cách phân biệt hai sản phẩm: subtotal theo tiền nguồn và amount quy đổi. Tỷ giá cố định V1 của bài là 1 EUR=1,10 USD, không phải tỷ giá thị trường hoặc tỷ giá đã được xác nhận trong SAP.

```text
X01: +100 EUR -> +110 USD
X02:  -20 EUR ->  -22 USD
X03:  +50 USD ->  +50 USD, identity
Nguồn bản địa: 80 EUR và 50 USD, không có một tổng130 chung.
Measure FX-V1: dương160 USD, âm-22 USD, net138 USD.
```

Không so 138 USD với 80 EUR hoặc 130 là phép cộng bỏ currency. Không ghi đè amount nguồn để hai cột khớp; giữ base measure và conversion measure có tên khác nhau. Nếu X02 thiếu rate, phần hợp lệ 160 USD có một dòng lỗi, không phải 138 hoặc 160 đã được chứng nhận đầy đủ.

Trong SAC model có measures, việc gán currency cho base measure nhận diện đơn vị của dữ liệu, không tự áp quy đổi. Cấu hình conversion và tùy chọn ngày/type/version phải được kiểm riêng; cần đối chiếu đúng loại model và phiên bản. [Work with Currencies in a Model with Measures, 2023.20](https://help.sap.com/doc/00f68c2e08b941f081002fd3691d86a7/2023.20/en-US/92cab98504dc479fb19740a2715241bd.html).

### 5.2. Làm tròn khác định nghĩa không phải dữ liệu thiếu

Ví dụ toán học riêng: ba giá trị trung gian cùng đơn vị là 0,335;0,335;−0,005. Nếu contract dùng làm tròn tới 2 chữ số theo quy tắc điểm giữa ra xa 0:

```text
Làm tròn dòng rồi cộng: 0,34 + 0,34 - 0,01 = 0,67
Cộng thô rồi làm tròn:  ROUND(0,665, 2) = 0,67
```

Ca trên cùng số cuối, nên chưa có năng lực phân biệt thứ tự. Dùng ca khác gồm 0,335 và 0,335:

```text
A, làm tròn dòng: 0,34 + 0,34 = 0,68
B, làm tròn tổng: ROUND(0,670, 2) = 0,67
Delta A-B = +0,01
```

Đây là quy tắc toán học được ghi cho fixture, không suy mặc định mọi hàm SAP đều dùng cùng mode. Khi triển khai, ghi rõ engine, kiểu số thập phân, hạt, mode và bước rounding. Không dùng số thực nhị phân để tạo oracle tài chính mà không kiểm precision. Không tăng tolerance lên 0,01 chỉ để hai measure khác định nghĩa được coi là giống nhau.

DT-06 dùng số nguyên triệu đồng, không có phép quy đổi hay rounding để giải thích ba dòng thiếu. Lấy “chênh do làm tròn” làm lý do cho A+120/B−120 là sai phân loại. Luôn kiểm tập khóa, đơn vị, dấu và biên trước khi tìm một giải thích về precision.

### 5.3. Tránh quy đổi hai lần và đọc nhầm presentation

Nếu Datasphere đã tạo amount USD từ EUR, một conversion khác ở SAC có thể là một measure hợp lệ khác hoặc một lỗi quy đổi lặp tùy thiết kế. Không chỉ nhìn nhãn USD. Cần lần theo base measure, tiền đầu vào, rate policy và mốc tính. Với live Datasphere model, khả năng conversion trong story có điều kiện model cụ thể; không mặc định mọi story đều tự thực hiện được cùng quy tắc. [Perform Currency Conversion for a Datasphere Model (Optimized)](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/4a586e4c721542769cc209f31e374e50.html).

Giữ số gốc đủ độ chính xác để đối soát; chuỗi đã định dạng “0,1 tỷ” hoặc “43 chiếc” chỉ phục vụ hiển thị. Một export để làm bằng chứng phải chỉ rõ currency/unit và scale, không làm mất các field đó khi chuyển từ model sang CSV.

## 6. Tổ chức kiểm chứng từ CDS đến Datasphere, BW/4HANA và SAC

### 6.1. Không để tổng hợp làm mất dấu vết

```mermaid
flowchart TD
    A["Chốt contract: measure, biên, quyền"] --> B["Đọc nguồn có khóa và unit"]
    B --> C{"Đủ key, amount, currency hoặc unit?"}
    C -->|"Không"| D["Giữ lỗi, chặn tổng đầy đủ"]
    C -->|"Có"| E["Chuẩn hóa scale và dấu"]
    E --> F{"Có quy đổi được duyệt?"}
    F -->|"Có"| G["Giữ policy và trạng thái từng dòng"]
    F -->|"Không"| H["Tách nhóm tiền hoặc unit nguồn"]
    G --> I["So khóa, field, P/M/net theo nhóm"]
    H --> I
    I --> J{"Khớp và đủ phạm vi?"}
    J -->|"Không"| K["Truy delta về khóa và retest"]
    J -->|"Có"| L["Thử quyền, replay, export và ghi phạm vi ký"]
```

Trình tự này là thiết kế kiểm chứng học tập. Nó không mô tả tên node chính thức hoặc một tính năng tự có thể bảo đảm toàn bộ các cổng trong mọi SAP tenant.

### 6.2. Trách nhiệm ở từng tầng

**CDS và đường đọc nguồn.** Xác minh entity được phép dùng, amount/quantity semantics, khóa và filter. So raw/external value theo đúng tuyến; không coi một phép SELECT bảng thấp hơn là oracle tương đương với analytical query có công thức/phân quyền khác. Không tự sửa DCL hoặc tăng quyền để ép hai kết quả bằng nhau.

**Datasphere.** Giữ các field reference currency/unit trong model, cấu hình phép tổng hợp và conversion measure có chủ đích. Tài liệu Define Measures phân biệt loại measure và cấu hình aggregate; cũng nêu khác biệt giữa exception aggregation trong tiêu thụ và data preview. Vì vậy cần đối chiếu bằng đúng tầng tiêu thụ, không chỉ ảnh preview. [Define Measures](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/d430469a36ba4d5fa2fc90ee8cf7b944.html).

**BW/4HANA.** Ghi key figure được chọn và vai trò tiền/unit, phép tổng hợp, chuyển đổi và filter của query đang kiểm. Không cộng cả giá trị trước và sau chuyển đổi hoặc cộng ảnh lặp của cùng trạng thái. Với dữ liệu cuối kỳ, tỷ lệ hoặc exception aggregation, lấy đúng định nghĩa query làm phần contract; không áp SUM phẳng thay cho định nghĩa đó. Phần logic kiểm khóa/dấu trong bài không cam kết một record mode cho mọi nguồn BW.

**SAC.** Kiểm tên measure thực, currency/unit, scale hiển thị, filter, phiên import/live và công thức story. Cùng số 120 trên tile và export chưa đủ nếu một bên tính VND, bên kia triệu VND hoặc cột quantity bị làm mất unit. Thử bằng danh tính cuối, không mặc định một người thiết kế xem được dữ liệu là người dùng chỉ A cũng được xem.

### 6.3. Truy vấn số kiểm soát chỉ đọc

Ví dụ SQL sau dùng bảng học tập giả định `EDU_RECON_ROWS`, **không phải bảng SAP chuẩn**. Bảng đã được chuẩn hóa ở hạt một khóa/dòng/side, chứa `Side='SRC'/'TGT'`, `SnapshotId`, `CompanyCode`, `MeasureId`, `CurrencyCode`, `AmountVND`. Amount dùng VND nguyên, không phải triệu VND. `SnapshotId='DT06_C18'` ở cả hai side có nghĩa mỗi side được căn chỉnh với cùng biên; không chỉ gắn cùng nhãn cho hai tập chưa chứng minh nhất quán.

Phạm vi bảng chứng cứ này chỉ dành cho measure `SIGNED_REVENUE_POSTINGDATE` của DT-06. Cổng preflight phải kiểm `MeasureId` không-null/không-rỗng và đúng định nghĩa đã chốt trước khi dùng điều kiện WHERE bên dưới; nhãn measure sai không được âm thầm biến thành dòng ngoài phạm vi. Nếu bảng thực chứa nhiều measure hợp lệ, cần xác định riêng tập chứng cứ và hạt của từng measure, không áp kiểm khóa một-measure cho toàn bảng rồi báo trùng giả.

Chạy truy vấn trên bản chứng cứ được phép, không tạo hoặc sửa dữ liệu SAP thật:

```sql
SELECT
    Side, SnapshotId, CompanyCode, MeasureId, CurrencyCode,
    COUNT(*) AS PhysicalRows,
    COUNT(AmountVND) AS NonNullAmountRows,
    SUM(CASE WHEN AmountVND IS NULL THEN 1 ELSE 0 END) AS NullAmountRows,
    SUM(CASE WHEN CurrencyCode IS NULL OR TRIM(CurrencyCode) = ''
             THEN 1 ELSE 0 END) AS MissingCurrencyRows,
    SUM(CASE WHEN AmountVND > 0 THEN AmountVND ELSE 0 END) AS PositiveVND,
    SUM(CASE WHEN AmountVND < 0 THEN AmountVND ELSE 0 END) AS NegativeVND,
    SUM(CASE WHEN AmountVND = 0 THEN 1 ELSE 0 END) AS ZeroRows,
    SUM(AmountVND) AS ObservedNetVND
FROM EDU_RECON_ROWS
WHERE SnapshotId = 'DT06_C18'
  AND MeasureId = 'SIGNED_REVENUE_POSTINGDATE'
GROUP BY Side, SnapshotId, CompanyCode, MeasureId, CurrencyCode;
```

`ObservedNetVND` chỉ là tổng quan sát, chưa là tổng được chứng nhận nếu cột lỗi khác 0, nếu count/tập khóa sai hoặc thiếu phạm vi. Nhóm thiếu currency vẫn phải hiện và chặn cổng; không lọc `CurrencyCode='VND'` trước kiểm lỗi rồi nói mọi dòng đều VND. Kết quả đúng sau phục hồi có nguồn và đích A0 VND/B120.000.000 VND, P240.000.000/M−120.000.000 toàn bộ.

Kiểm khóa tách khỏi kiểm giá trị:

```sql
SELECT Side, SnapshotId, SourceSystem, CompanyCode, FiscalYear,
       DocumentNo, ItemNo, COUNT(*) AS Copies
FROM EDU_RECON_ROWS
WHERE SnapshotId = 'DT06_C18'
GROUP BY Side, SnapshotId, SourceSystem, CompanyCode, FiscalYear,
         DocumentNo, ItemNo
HAVING COUNT(*) <> 1;
```

Cổng trước đó phải kiểm các thành phần key không-null/không-rỗng. Không chỉ `COUNT(DISTINCT amount)`, vì hai dòng hợp lệ có cùng amount không phải một giao dịch. Với mã có số 0 đầu, giữ kiểu và chuẩn hóa có thẩm quyền, không chuyển sang số chỉ để join nhanh hơn.

### 6.4. Xuất chênh theo khóa, không chỉ theo số tổng

Sau khi kiểm mỗi side duy nhất theo khóa và unit hợp lệ, có thể full outer join nguồn/đích để tìm thiếu/thừa/sai field. Tên bảng trong ví dụ vẫn là tên học tập; biến thể cú pháp tùy engine cần được người triển khai kiểm tra:

```sql
WITH S AS (
    SELECT * FROM EDU_RECON_ROWS
    WHERE Side = 'SRC' AND SnapshotId = 'DT06_C18'
), T AS (
    SELECT * FROM EDU_RECON_ROWS
    WHERE Side = 'TGT' AND SnapshotId = 'DT06_C18'
)
SELECT
    COALESCE(S.SourceSystem,T.SourceSystem) AS SourceSystem,
    COALESCE(S.CompanyCode,T.CompanyCode) AS CompanyCode,
    COALESCE(S.FiscalYear,T.FiscalYear) AS FiscalYear,
    COALESCE(S.DocumentNo,T.DocumentNo) AS DocumentNo,
    COALESCE(S.ItemNo,T.ItemNo) AS ItemNo,
    CASE WHEN S.DocumentNo IS NULL THEN 'EXTRA_TARGET'
         WHEN T.DocumentNo IS NULL THEN 'MISSING_TARGET'
         ELSE 'FIELD_MISMATCH' END AS DifferenceType,
    S.AmountVND AS SourceAmountVND, T.AmountVND AS TargetAmountVND,
    S.CurrencyCode AS SourceCurrency, T.CurrencyCode AS TargetCurrency
FROM S FULL OUTER JOIN T
 ON S.SourceSystem = T.SourceSystem
AND S.CompanyCode = T.CompanyCode
AND S.FiscalYear = T.FiscalYear
AND S.DocumentNo = T.DocumentNo
AND S.ItemNo = T.ItemNo
WHERE S.DocumentNo IS NULL OR T.DocumentNo IS NULL
   OR S.AmountVND <> T.AmountVND
   OR (S.AmountVND IS NULL AND T.AmountVND IS NOT NULL)
   OR (S.AmountVND IS NOT NULL AND T.AmountVND IS NULL)
   OR S.CurrencyCode <> T.CurrencyCode
   OR (S.CurrencyCode IS NULL AND T.CurrencyCode IS NOT NULL)
   OR (S.CurrencyCode IS NOT NULL AND T.CurrencyCode IS NULL)
   OR S.MeasureId <> T.MeasureId;
```

Ở ví dụ này, key bắt buộc có DocumentNo nên dùng nó làm cờ hiện diện được sau preflight. Các trường bắt buộc như MeasureId phải được kiểm non-null trước; nếu so field tùy chọn thì thêm quy tắc null/chuỗi rỗng rõ ràng theo contract. Không dùng SQL mẫu như một công cụ có thể tự phát hiện mọi sai ngữ nghĩa.

Nếu full outer join báo bốn khóa khớp nhưng amount K3=80/K4=40, net B vẫn 120, count/P/M vẫn khớp. Hai dòng diff +5/−5 phải khiến cổng field FAIL. Sửa mapping gây phân bổ sai, nạp lại và retest K3=75/K4=45; không tạo dòng điều chỉnh 0 hoặc coi tổng delta 0 là PASS.

## 7. Quy trình vận hành một lần đối soát

### 7.1. Chạy theo thứ tự ít gây kết luận nhầm

1. Chốt contract và bản chứng cứ nguồn, đích; ghi rõ measure tiền và phần lượng có/không có dữ kiện.
2. Xác minh quyền đọc, source/target version và biên, không so nguồn mới nhất với đích cũ.
3. Kiểm lỗi key, amount, currency/unit, type và scale. Đếm lỗi trước khi lọc hoặc tổng hợp.
4. So số dòng vật lý, khóa phân biệt, tập thiếu/thừa, sau đó so field theo khóa.
5. Tính P/M/net và subtotal theo công ty/currency hoặc vật tư/unit. Không gộp nhóm chưa tương thích.
6. Nếu có conversion, so riêng lượng/tiền nguồn với oracle nguồn và measure đích với oracle conversion. Kiểm count chuyển đổi thành công/thất bại.
7. Truy các delta về batch/run và quy tắc mapping/filter. Sửa tại tầng gây lỗi theo thủ tục được duyệt, giữ chứng cứ cũ.
8. Retest cùng baseline/biên và replay; kiểm total, drill-down, filter, export và quyền ở consumer.
9. Chỉ đổi phiên công bố sau khi các cổng bắt buộc đạt và người có thẩm quyền xác nhận. Kiểm lịch tiếp theo để lỗi không quay lại.

Không cần chạy một full load rộng chỉ vì subtotal sai. Có thể dùng phạm vi thử hữu hạn đã được duyệt để phân biệt giả thuyết; lựa chọn phục hồi thật phải phù hợp khả năng nguồn/consumer, retention và điểm durable, không dựa vào giờ job đơn thuần.

### 7.2. Kiểm quyền không được dùng oracle ngoài phạm vi

- U-A: K1/K2, hai dòng, P120/M−120/net 0.
- U-B: K3/K4, hai dòng, P120/M0/net 120.
- U-AB: bốn dòng, P240/M−120/net 120.
- U-0: không được xem chi tiết hoặc tổng hợp; không biến lỗi truy vấn thành ca deny PASS.

Trước sửa, U-B không có dòng; sau sửa, U-A có hai dòng bù trừ. Một UI cùng hiển thị 0 hoặc trống không giải thích được khác biệt. Phải giữ status truy cập, count và khóa trong bằng chứng được chia sẻ đúng quyền. Tổng 120 của U-B cũng không chứng minh người đó nhìn được A.

### 7.3. Phân loại lỗi để giao đúng người

| Dấu hiệu | Cần phân biệt | Hướng xử lý có bằng chứng |
|---|---|---|
| Tổng bằng nhau, công ty khác | Thiếu lượt, sai filter hoặc mapping công ty | Diff khóa/công ty; nối nhật ký L2/L3 |
| Net lệch gấp 1000 hoặc 1.000.000 | Scale hiển thị, parse hay bước shift | So raw value, schema và từng biến đổi, không đổi rate |
| Tiền đúng nhưng quantity sai | Khác hạt, unit, master hoặc lookup nhân dòng | Giữ kiểm tiền riêng; kiểm quantity theo vật tư/unit |
| Count đúng, net đúng nhưng field sai | Phân bổ nhầm, hoán đổi hoặc thuộc tính cũ | So field theo khóa, không nới dung sai tổng |
| Một currency/unit mất khỏi tổng | Inner join conversion, filter hoặc lỗi bị loại | Count nguồn/đích/lỗi và tập khóa trước/sau |
| Story khác query | Ngữ nghĩa/aggregation, filter, version hoặc presentation | Dùng cùng contract và đường tiêu thụ, không sửa source theo ảnh chụp |
| Replay đổi số | Append ảnh, khóa sai hoặc áp additive hai lần | Xác định log hay current, sửa semantics và retest |

## 8. Ma trận kiểm thử độc lập

T01–T12 dùng DT-06. T13–T17 dùng QTY-01. T18–T20 dùng FX/rounding độc lập. Không cộng kết quả các ca; ca nào ghi D2 thì bắt đầu từ hiện trạng chuẩn D2, không kế thừa lỗi của ca trước.

| Ca | Đầu vào/thao tác | Kết quả bắt buộc |
|---|---|---|
| T01 | Nguồn C18 chuẩn | 4 dòng/4 khóa, A0/B120, P240/M−120/net 120 triệu VND |
| T02 | D0 chỉ K1 | FAIL dù net 120; thiếu K2/K3/K4, A+120/B−120 |
| T03 | Chỉ khôi phục L2 từ D0 | 2 khóa, A0/B0/net 0; HOLD vì L3 thiếu |
| T04 | Chỉ khôi phục L3 từ D0 | 3 khóa, A120/B120/net 240; K2 vẫn thiếu |
| T05 | Phục hồi đủ L2/L3 | D2 bốn khóa, toàn bộ field/P/M/công ty chuẩn |
| T06 | D2 đổi K2 từ−120 thành+120 | 4 khóa nhưng P360/M0/net 360; FAIL dấu |
| T07 | D2 append lại K1/K2 | 6 dòng/4 khóa, net 120 vẫn đúng; P360/M−240, FAIL trùng |
| T08 | D2 nhận lại L2/L3 đúng contract | Vẫn 4 dòng/4 khóa và field chuẩn; raw log có thể tăng |
| T09 | K3=80/K4=40 thay 75/45 | Count/P/M/net/công ty đều khớp; FAIL field với delta+5/−5 |
| T10 | K4 amount null nhưng khóa có | 4 khóa,1 amount lỗi; phần cộng được 75, không có net đầy đủ |
| T11 | Đích lưu 120.000.000 VND, nguồn 120 triệu VND | PASS scale chỉ khi chuẩn hóa đúng; không dùng delta hai số thô |
| T12 | U-A/U-B/U-AB/U-0 đọc/export D2 | Kết quả đúng phần 7.2, không rò khóa/tổng ngoài quyền |
| T13 | QTY-01 chuẩn | M-A23 EA, M-B20 EA, nhóm EA 43; M-C2,5 KG riêng |
| T14 | Q04 dùng hệ số 12 thay 24 | Nhóm EA 31; FAIL quy cách, không giải thích bằng rounding |
| T15 | Q01 bị join hai bản quy cách | Nhóm EA 67 và tăng count; FAIL cardinality |
| T16 | Loại Q02/Q05 vì âm | Nhóm EA 53; FAIL mất dòng trả |
| T17 | Q04 thiếu hệ số | 1 lỗi, phần EA 19; chặn chứng nhận tổng 43/19 đầy đủ |
| T18 | FX-01/V1 chuẩn | Tiền nguồn 80 EUR/50 USD, measure chuyển đổi 138 USD |
| T19 | FX-01 thiếu rate cho X02 | 1 lỗi, phần 160 USD; không ký tổng đủ |
| T20 | Hai giá trị 0,335, rounding theo dòng so theo tổng | A0,68/B0,67, delta 0,01; khác contract chứ không tự là lỗi tải |

Ở T10, phần cộng được là K1+K2+K3=75 triệu VND. Ghi “75 có 1 lỗi” khác “nguồn đã giảm còn 75”. Ở T17/T19, số phần hợp lệ là số chẩn đoán, không phải chỉ tiêu chính thức. Nếu engine được cấu hình dừng truy vấn khi conversion lỗi, quan sát thực tế có thể là error thay vì một bảng partial; hồ sơ phải ghi đúng hành vi đó, không tự điền số partial như thể hệ thống đã trả.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai hoặc hệ quả | Cách sửa đúng tầng |
|---|---|---|
| Chỉ so tổng ròng | DT-06 net 120 che A+120/B−120 | So subtotal, tập khóa, P/M và field |
| Bỏ currency/unit trước GROUP BY | Gộp các đại lượng không tương thích | Giữ reference và tách nhóm hoặc conversion có contract |
| Gắn nhãn USD sau khi SUM tiền nguồn | Không có phép chuyển đổi nào xảy ra | Tạo conversion measure riêng và giữ base measure |
| Đổi dấu theo nhãn đảo lần thứ hai | K2−120 thành+120, net 360 | Chốt nguồn dấu và kiểm từng dòng |
| Loại amount/quantity âm | Mất điều chỉnh, trả hàng hoặc đảo hợp lệ | Validate semantics, không dùng dấu làm filter chung |
| Lấy amount làm khóa | Hai chứng từ hợp lệ cùng tiền bị gộp | Dùng tuple khóa theo hạt, kiểm bản lặp theo key |
| Dùng SUM DISTINCT để chữa join | Gộp theo giá trị thay vì đối tượng | Sửa cardinality và khóa lookup, retest count/field |
| Dùng hệ số BOX chung | M-A/M-B khác quy cách | Lookup theo vật tư/quan hệ/phiên có thẩm quyền |
| Nhận total của nhóm khác unit |43 EA+2,5 KG bị gọi 45,5 | Không tạo grand total đó; giữ đại lượng riêng |
| Thay null bằng 0 trước kiểm lỗi | SUM trông hợp lệ trong khi dữ liệu thiếu | Giữ count lỗi, trạng thái đầy đủ và khóa xử lý |
| So số đã rút gọn | Chart làm tròn có thể che delta | So base precision/scale; presentation là kiểm riêng |
| Tăng tolerance để bỏ mọi lệch | Che sai đơn vị, thiếu dòng hoặc khác measure | Phân loại nguyên nhân trước; dung sai cần cơ sở/người duyệt |
| Cộng log giao nhận như hiện trạng | Retry nhân amount dù key không mới | Chốt semantics raw/current và kiểm replay |
| Tự gán quantity cho DT-06 | Tạo dữ kiện không có nguồn | Ghi NOT_PROVIDED, bổ sung nguồn lượng bằng yêu cầu riêng |
| Giữ số chưa chuyển đổi nhưng gắn unit đích | 500 G có thể bị hiểu thành 500 KG dù query vẫn trả số | Kiểm chính sách lỗi, giữ unit gốc/trạng thái và chặn tổng đầy đủ đến khi retest |
| Lấy admin ký quyền cuối | Bỏ sót giới hạn theo công ty và đường export | Oracle theo từng danh tính, thử đúng đường tiêu thụ |
| Ghi PASS production từ fixture | Thiếu bằng chứng tuyến, commit, quyền và tải thật | Giữ PASS fixture/NOT_TESTED runtime và cổng ký có phạm vi |

## Bài thực hành

Các bài độc lập. Với DT-06, dùng triệu VND và mốc 18:00; không thêm giao dịch, thuế, tỷ giá hay quantity. Với QTY-01/FX-01, dùng đúng bộ độc lập ở phần 4/5.

### Bài 1. Hai tổng 120 có đủ để ký?

Đích chỉ có K1. Tính delta theo A/B/tổng; nêu ba khóa thiếu và so P/M/count. Viết một câu kết luận để người phụ trách công bố hiểu vì sao chưa được ký dù net bằng nguồn.

### Bài 2. Các tổng đều khớp nhưng field sai

Từ D2, một phép biến đổi trả K3=80/K4=40, hai dòng A giữ nguyên. Tính P/M/net của đích và delta theo khóa K3/K4. Count và tổng theo công ty có phát hiện được không? Viết một retest bắt buộc.

### Bài 3. Lượt phục hồi dừng giữa L3

K1/K2/K3 đã commit rồi tác vụ timeout. Lần tiếp tục append nguyên K3/K4. Tính count vật lý/khóa phân biệt, A/B/net/P/M. Nêu trạng thái đúng cần đạt và bằng chứng tối thiểu để chọn điểm tiếp tục mà không mặc định timeout nghĩa là chưa ghi.

### Bài 4. Quy đổi lượng và ca thiếu hệ số

Tính M-A/M-B và nhóm EA của QTY-01. Sau đó xét riêng ca hệ số Q04 thiếu và ca Q01 join hai bản quy cách. Trong mỗi ca, số phần hợp lệ hoặc số sai là bao nhiêu, có được công bố không? Vì sao không thể lấy tổng 43 EA cộng 2,5 KG?

### Bài 5. Tiền khác mã và làm tròn

Tính subtotal tiền nguồn và total USD của FX-01. Nếu X02 thiếu rate thì số 160 USD nên ghi nhãn thế nào? Với hai số 0,335 cùng unit, so kết quả làm tròn 2 chữ số theo dòng và theo tổng theo mode đã nêu. Có thể tự kết luận pipeline làm mất 0,01 không?

### Bài 6. Viết phiếu nghiệm thu có giới hạn

Viết tối đa tám dòng cho `AMOUNT-UOM-DT06/C18`: before/after, unit/scale, quyền, replay, phần lượng chưa có dữ kiện, phân biệt fixture với runtime và trách nhiệm ký. Thêm một điều kiện Given–When–Then cho export của U-B. Không gán cho người dùng này quyền xem A.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án sáu bài thực hành</summary>

**Bài 1.** Delta A=120−0=+120; B=0−120=−120; tổng 0. Thiếu S1/A/2026/61002/10, S1/B/2026/62001/10, S1/B/2026/62002/10. Nguồn 4/4/P240/M−120; đích 1/1/P120/M0. Kết luận: “Net 120 khớp do sai lệch công ty bù nhau; chưa đầy đủ C18, phải sửa lọc âm và khôi phục L2/L3 rồi so khóa/field trước công bố.”

**Bài 2.** Đích P=120+80+40=240, M−120, net 120; A0/B120, count 4 và bốn khóa đều khớp. K3 delta+5; K4 delta−5. Chỉ so các tổng không bắt lỗi; cần diff amount theo khóa. Retest: từ cùng oracle C18 và mapping đã sửa, nhận đúng K3=75/K4=45, không có field diff, P/M/net/count/quyền vẫn chuẩn.

**Bài 3.** Sau append, K3 có hai bản:5 dòng vật lý,4 khóa phân biệt; A0/B195/net 195, P315/M−120. Trạng thái đúng 4/4, A0/B120/net 120, P240/M−120. Giữ run/object/attempt, nguồn và biên đã đọc, payload hoặc delivery reference được phép, điểm durable đã áp dụng, trạng thái hiện tại theo khóa và semantics retry. Chọn cơ chế phục hồi được tuyến hỗ trợ; không tự đẩy checkpoint hoặc xóa mù. Retest giao lại không đổi bốn khóa/field và các tổng.

**Bài 4.** M-A=24−6+5=23 EA, M-B=24−4=20 EA, nhóm 43 EA. Thiếu Q04: phần hợp lệ 19 EA,1 lỗi, không ký tổng đầy đủ; sửa nguồn quan hệ/mapping rồi retest 43. Nhân Q01:67 EA và thêm một dòng vật lý, FAIL; sửa cardinality, không chia tổng. KG và EA khác đại lượng nên không có grand total 45,5; giữ 43 EA và 2,5 KG với phạm vi rõ.

**Bài 5.** Tiền nguồn 80 EUR/50 USD. Conversion V1:110−22+50=138 USD. Thiếu X02:160 USD là phần đã chuyển đổi của hai dòng, còn một lỗi rate, NOT_CERTIFIED đầy đủ; nếu runtime dừng query thì ghi error thực tế. Rounding theo dòng 0,34+0,34=0,68; làm tròn tổng 0,670 thành 0,67; delta+0,01. Hai quy tắc khác nhau tạo hai measure; cần chốt contract và kiểm engine, không từ đó suy mất dữ liệu hoặc tự tăng dung sai.

**Bài 6.** Phiếu mẫu: “DT-06/C18, S1/0L/kỳ 06/2026, signed revenue theo PostingDate, triệu VND. Trước 1 khóa/120, A120/B0; sau 4 khóa/120, A0/B120, P240/M−120. Đã sửa L2 và khôi phục L3, replay không đổi khóa/amount. U-A2/0, U-B2/120, U-AB4/120; U-0 không đọc chi tiết/tổng. Quantity NOT_PROVIDED, không ký phần lượng. PASS phép tính fixture; tuyến/commit/quyền/runtime SAC chưa chạy ghi NOT_TESTED. Nghiệp vụ ký công thức; phát triển khóa/mapping; phân tích oracle/quyền; vận hành log/chạy bù/lịch/công bố.” GWT: Given D2/C18 và U-B chỉ có quyền B; When mở hoặc xuất measure qua đường tiêu thụ; Then chỉ có K3/K4, mỗi khóa đúng một lần, tương ứng 75/45 triệu VND, net 120, không có khóa A hoặc tổng ngoài quyền. Khi nghiệm thu thật, điền giá trị quan sát thay cho các kỳ vọng minh họa.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ currency/unit là cần nhưng chưa đủ để một phép SUM có nghĩa?
2. DT-06 có total 120 trước và sau sửa. Những số kiểm soát nào thay đổi?
3. Có thể coi quantity chưa được nguồn cung cấp là 0 để hoàn tất checklist không?
4. Vì sao `SUM(DISTINCT amount)` không phải biện pháp loại bản ghi trùng?
5. Khác biệt giữa scale hiển thị triệu VND và conversion EUR→USD là gì?
6. Một query bỏ dòng null có thể trả được một số hợp lý. Cần bằng chứng gì trước khi ký?
7. Vì sao cùng 43 EA vẫn nên giữ subtotal theo vật tư khi đối soát QTY-01?
8. Bằng chứng nào còn thiếu khi chỉ có phép tính fixture đúng mà chưa chạy SAP?
9. Vì sao một kết quả số không-null sau lỗi chuyển đổi vẫn chưa chứng minh đó là lượng theo unit đích?

<details>
<summary>Mở gợi ý chín câu tự kiểm tra</summary>

1. Còn phải cùng measure, vai trò, hạt, tập khóa, biên, dấu, quyền và phép tổng hợp. Tồn và phát sinh hoặc kế hoạch và thực tế không trở thành cộng được chỉ vì cùng unit.
2. Dòng/khóa 1→4; A120→0, B0→120; P120→240, M0→−120; tập thiếu ba khóa biến mất và field từng khóa đúng. Net 120 không thay.
3. Không. NOT_PROVIDED khác 0; không có nguồn hoặc contract quantity thì không ký phần đó. Mini fixture lượng độc lập không bổ sung dữ kiện vào DT-06.
4. Nó loại giá trị trùng, không nhận diện đối tượng. Hai khóa hợp lệ cùng amount có thể bị gộp, còn hai bản cùng khóa nhưng amount khác có thể vẫn còn. Sửa khóa/cardinality và so từng khóa.
5. Scale hiển thị giữ nguyên giá trị kinh tế và mã tiền; conversion tạo measure đích theo rate policy. Cả hai phải kiểm riêng, không chỉ đổi nhãn.
6. Count nguồn/đích/lỗi, tập thiếu/thừa, field và trạng thái đầy đủ cùng biên. Tổng partial không được ký là đầy đủ; giữ khóa lỗi và cách sửa/retest, không lấp 0.
7. Hệ số phụ thuộc vật tư; lỗi phân bổ giữa M-A/M-B có thể bù nhau ở total. Cần đúng quy cách/hiệu lực và quantity từng khóa, không chỉ grand total.
8. Nguồn/release/interface/consumer được hỗ trợ, actual metadata/mapping/biên/commit, lần chạy, quyền qua đường tiêu thụ/export, replay/phục hồi, hiệu năng và người xác nhận. Ghi NOT_TESTED cho phần chưa đo, không tự điền PASS.
9. Chính sách có thể giữ nguyên số khi không chuyển đổi được. Phải kiểm trạng thái từng khóa và unit gốc; Q07 giữ 500 G không trở thành 500 KG. Chỉ sau sửa và retest mới nhận 0,5 KG, nhóm M-C 2,5 KG cùng hai khóa và không còn lỗi.

</details>

## Checklist nghiệm thu đối chiếu tiền và lượng

- [ ] Hai phía dùng cùng định nghĩa measure, phạm vi nghiệp vụ và biên dữ liệu đã chứng minh.
- [ ] Amount giữ đúng currency, vai trò tiền, dấu và scale; không gắn nhãn thay quy đổi.
- [ ] Quantity giữ đúng unit, đại lượng và hạt; dữ kiện chưa có ghi NOT_PROVIDED.
- [ ] Không cộng tiền khác mã hoặc lượng khác đại lượng khi chưa có contract chuyển đổi.
- [ ] Khóa đầy đủ không-null/không-rỗng, count vật lý và count khóa được kiểm riêng.
- [ ] Tập khóa thiếu/thừa và field theo khóa được đối chiếu, không chỉ total.
- [ ] Có P/M/net, count số 0 và count lỗi trong nhóm công ty/currency hoặc vật tư/unit.
- [ ] Dòng âm, bản đảo và quantity trả được giữ đúng ngữ nghĩa, không lọc chung theo dấu.
- [ ] Hệ số/rate có nguồn, khóa, chiều, hiệu lực và phiên; không có lookup nhiều bản ngoài contract.
- [ ] Chuyển đổi lỗi/null không bị âm thầm bỏ hoặc lấp 0; tổng partial có nhãn/chặn công bố.
- [ ] Chính sách lỗi chuyển đổi được thử; số giữ nguyên còn unit gốc/trạng thái và không lọt vào tổng theo unit đích.
- [ ] Phân biệt số đã lưu, conversion measure và số đã định dạng/thu gọn ở consumer.
- [ ] Rounding/precision/hạt tính đã ghi; không nới dung sai để che sai định nghĩa.
- [ ] Join bổ sung quantity/master/text không làm nhân hoặc mất amount gốc.
- [ ] Replay giữ đúng hiện trạng và field, dù raw log ghi nhiều lần giao nhận.
- [ ] Thử tổng, drill-down, filter và export bằng từng danh tính đúng quyền.
- [ ] Giữ quan sát lỗi, version mapping và retest nối đúng baseline/biên.
- [ ] DT-06 chỉ ký phần tiền có dữ kiện; QTY-01/FX-01 là các bộ độc lập.
- [ ] Phiếu ký ghi rõ PASS fixture, runtime đã thử/chưa thử và trách nhiệm trước khi đổi phiên công bố.

## Tài liệu tham khảo

Nguồn sau hỗ trợ khái niệm/cấu hình sản phẩm, không cung cấp bộ chứng từ hoặc oracle của bài. Chọn đúng edition/release/engine và loại model khi áp dụng. DT-06 là dữ liệu học tập được cung cấp; QTY-01, FX-01, SQL và các phiếu trong bài là thiết kế minh họa riêng, không phải log SAP đã thực thi.

1. [SAP Help — CDS amount field, ABAP Keyword Documentation classic 2025](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-amount-field?locale=en-US&state=PRODUCTION&version=classic_2025): amount và liên kết currency key.
2. [SAP Help — CDS quantity field, ABAP Keyword Documentation classic 2025](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-quantity-field?locale=en-US&state=PRODUCTION&version=classic_2025): quantity và liên kết unit key.
3. [SAP Help — Semantics Annotations, ABAP Platform 2021](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/fbcd3a59a94148f6adad80b9c97304ff.html?locale=en-US&state=PRODUCTION&version=202110.002): quan hệ amount–currency/quantity–unit bằng annotation.
4. [SAP Help — CDS View Entity, aggr_expr](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/ABENCDS_AGGREGATE_FUNCTIONS_V2.html): phép tổng hợp, GROUP BY và hành vi null trong phạm vi CDS được mô tả.
5. [SAP Help — Define Measures, SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/d430469a36ba4d5fa2fc90ee8cf7b944.html): cấu hình measure/aggregation và lưu ý preview so với consumption.
6. [SAP Help — Create a Conversion Measure for Units, SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/965ce56c835b4e4aaf8712c106d91719.html?locale=en-US&state=PRODUCTION&version=cloud): conversion measure cho unit; không thay việc kiểm quan hệ đóng gói của vật tư.
7. [SAP Help — Work with Currencies in a Model with Measures, SAC 2023.20](https://help.sap.com/doc/00f68c2e08b941f081002fd3691d86a7/2023.20/en-US/92cab98504dc479fb19740a2715241bd.html): base currency, conversion measure và settings; gán currency không tự quy đổi.
8. [SAP Help — Perform Currency Conversion for a Datasphere Model (Optimized)](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/4a586e4c721542769cc209f31e374e50.html): điều kiện chuyển đổi trong story dùng live Datasphere model.
