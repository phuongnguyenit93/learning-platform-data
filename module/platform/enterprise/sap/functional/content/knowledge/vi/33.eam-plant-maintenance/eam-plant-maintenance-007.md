# Kiểm tra lượng phụ tùng đặt trước, đã xuất và hoàn trả khi lệnh kết thúc sớm

## 1. Mục tiêu và phạm vi

Trong quản lý bảo trì SAP EAM/PM, kết thúc công việc sớm không có nghĩa là mọi phụ tùng đã dự kiến đều được tiêu hao. Người kiểm chứng phải nối được dữ liệu của lệnh bảo trì với dự trữ vật tư, chứng từ kho và chi phí thực tế.

Sau bài này, người học có thể:

- Phân biệt lượng đặt trước, lượng đã xuất kho, lượng trả lại và lượng tiêu hao ròng.
- Phát hiện một dòng dự trữ còn mở sau khi trả phụ tùng, dù công việc đã dừng.
- Kiểm tra đúng lệnh, đúng dòng dự trữ và đúng tham chiếu khi ghi nhận hoàn trả.
- Giải thích ảnh hưởng đến tồn kho, chi phí vật tư và quyết toán lệnh mà không tính trùng.

Bài thuộc phạm vi SAP Functional: đối chiếu EAM/PM với quản lý tồn kho MM và kế toán FI/CO. Chỉ thực hành trên hệ thống học tập hoặc bản sao được phép. Tên ứng dụng, màn hình và khả năng ghi nhận sau từng trạng thái phụ thuộc phiên bản SAP, quyền và cấu hình đang dùng.

## 2. Phân biệt bốn loại số lượng

| Khái niệm | Câu hỏi được trả lời | Không được suy ra |
|---|---|---|
| Đặt trước, reservation | Lệnh dự kiến cần bao nhiêu phụ tùng? | Hàng đã rời kho hoặc chi phí đã phát sinh |
| Xuất kho, goods issue | Đã có bao nhiêu phụ tùng được ghi xuất cho lệnh? | Tất cả đều đã lắp vào thiết bị |
| Hoàn trả | Bao nhiêu phụ tùng đã xuất được ghi nhận trả lại kho? | Dòng dự trữ tự động hết nhu cầu |
| Tiêu hao ròng | Sau xuất và trả, lệnh còn chịu bao nhiêu vật tư? | Lượng còn nằm tại hiện trường chắc chắn bằng không |

Đặt trước là nhu cầu hoạch định, không phải một lần di chuyển hàng. Vật tư đã đưa ra hiện trường nhưng chưa dùng vẫn phải được kiểm đếm. Nếu xuất đã ghi nhận trên SAP, việc mang vật tư về kho cần chứng từ phù hợp; chỉ sửa số lượng kế hoạch không làm tăng tồn kho trở lại.

Đối với xuất theo kế hoạch, SAP cần tham chiếu phù hợp để cập nhật lượng rút của dòng dự trữ. Chỉ gán số lệnh làm đối tượng chịu chi phí có thể tạo lần xuất ngoài kế hoạch mà không cập nhật reservation. Vì vậy phải kiểm tra cả đối tượng chịu chi phí lẫn tham chiếu dự trữ. [SAP Help: Entering a Goods Issue with Reference to an Order](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/8364bd534f22b44ce10000000a174cb4.html)

## 3. Đề thực hành: PM-22 kết thúc với phụ tùng không dùng hết

Dùng riêng nhánh bảo trì của tình huống NM-06, nhà máy NM01, tháng 06/2026, giờ Việt Nam. Không cộng chi phí này vào lệnh sản xuất MO-06 đã chốt giá thành.

| Dữ kiện | Giá trị |
|---|---|
| Thiết bị và vị trí | EQ-01 tại FL-01 |
| Thông báo và lệnh | BT-22 → PM-22 |
| Khoảng dừng bảo trì đã duyệt | 12:00–13:00 ngày 22/06 |
| Phụ tùng | Đặt trước 2 chiếc, xuất 2 chiếc, sau đó trả lại 1 chiếc |
| Đơn giá phụ tùng trong bài | 150.000 đồng/chiếc |
| Công nội bộ | 1,5 giờ × 200.000 đồng/giờ |
| Thời gian chuẩn bị | 30 phút trong tổng 1,5 giờ, nằm ngoài khoảng dừng máy |
| Dịch vụ | 250.000 đồng, xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ |
| Đối tượng nhận quyết toán | CC-01 |
| Thuế | Bỏ qua |

Đặt bài toán kiểm chứng: phần việc kết thúc sớm hơn dự kiến về nhu cầu phụ tùng, chỉ một chiếc được sử dụng và một chiếc được trả. Không suy ra giờ kết thúc mới hoặc tự giảm 1,5 giờ công đã cho. Bài không cung cấp mã vật tư, số reservation, số chứng từ kho hoặc tồn đầu kỳ; lấy các định danh đó từ bản sao thực hành, không tự bịa thành dữ kiện NM-06.

### Nhiệm vụ trước khi xem phần tự đối chiếu

1. Lập bảng theo dõi lượng đặt trước, xuất gộp, trả gộp và tiêu hao ròng.
2. Giải thích vì sao sau khi trả một chiếc có thể xuất hiện lại một chiếc nhu cầu mở.
3. Chỉ ra cách kết thúc nhu cầu không còn sử dụng mà vẫn giữ đủ lịch sử xuất và trả.
4. Tính biến động tồn kho và chi phí vật tư của PM-22.
5. Tính tổng chi phí cuối cùng và số tiền chuyển sang CC-01.
6. Nêu bằng chứng để phân biệt trả lại thật, đảo một lần xuất ghi sai và yêu cầu nhập lại bị gửi trùng.

Không cần tồn đầu kỳ để xác định biến động tồn. Nếu muốn báo tồn cuối tuyệt đối, phải có số đầu kỳ và toàn bộ giao dịch liên quan.

## 4. Mô hình đối chiếu

### 4.1. Chuẩn hóa dấu trước khi cộng

Với một vật tư, cùng đơn vị cơ sở, cùng lệnh và dòng dự trữ:

```text
R = lượng đặt trước theo kế hoạch được lưu làm mốc
I = tổng lượng xuất kho hợp lệ, trình bày dưới dạng số dương
T = tổng lượng hoàn trả/đảo xuất hợp lệ, trình bày dưới dạng số dương
N = I - T = lượng xuất ròng cho lệnh

Biến động tồn kho do nhánh này = -I + T
Chi phí vật tư ròng trong bài = N × đơn giá cố định
```

Không lấy cột lượng đã rút ròng trên màn hình rồi trừ lượng trả lần nữa. Nếu màn hình đã phản ánh số ròng, phải đối chiếu nó với `I - T`, không dùng nó làm `I`.

Khi xuất và đảo xuất có nhiều dòng, dựng chuỗi tham chiếu cho từng dòng chứng từ. Một dòng đảo đã làm giảm lần xuất tương ứng chỉ được tính một lần. Không cộng chứng từ hủy và chứng từ trả như hai lần nhập lại nếu chúng mô tả cùng một biến động.

### 4.2. Hai phép cân bằng khác nhau

**Cân bằng trách nhiệm vật tư tại hiện trường:**

```text
Lượng đã nhận để bảo trì
= lượng đã dùng + lượng đã trả + lượng còn giữ tại hiện trường
```

Trong nhánh chính không có thất thoát, phế liệu hay chuyển lệnh. Nếu thực tế có một trong các trường hợp này, phải tách dòng và yêu cầu chứng từ, không ép chênh lệch vào lượng đã dùng.

**Cân bằng nhu cầu của dòng dự trữ:**

```text
Nhu cầu còn lại theo số học = R - N
```

Công thức sau chỉ giải thích phần lượng chênh. Nó không thay thế việc đọc cờ hoàn tất, cờ xóa và trạng thái reservation. Một dòng đã kết thúc không còn nhu cầu có thể có kế hoạch lịch sử lớn hơn lượng tiêu hao ròng.

### 4.3. Cờ xuất cuối không phải chứng từ trả

Trong SAP, khi rút đủ lượng dự trữ, hệ thống có thể đặt cờ Final Issue tự động. Với rút một phần nhưng không cần cấp tiếp, có thể xác lập kết thúc dòng theo chức năng được hỗ trợ. Cờ này đánh dấu dòng hoàn tất, không ghi nhận hàng nhập lại và không tự giảm chi phí. [SAP Help: Changing the Final Issue Indicator](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/4a64bd534f22b44ce10000000a174cb4.html?locale=en-US)

Một lần trả/đảo xuất có tham chiếu có thể làm giảm lượng đã rút, tăng lại nhu cầu mở và bỏ cờ Final Issue đã được đặt do xuất đủ. Vì vậy phải đọc lại reservation **sau** khi ghi trả, không kết luận chỉ từ ảnh chụp trước trả. [SAP Help: Reversing a Planned Goods Issue](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/9564bd534f22b44ce10000000a174cb4.html)

## 5. Quy trình kiểm chứng trên bản sao SAP

### Bước 1: Chốt phạm vi và chụp dữ liệu trước điều chỉnh

Mở PM-22 ở chế độ xem, xác nhận liên kết BT-22, EQ-01, FL-01 và nhà máy NM01. Đọc danh sách component và ghi lại:

- Mã vật tư, đơn vị cơ sở, số lượng kế hoạch.
- Số reservation, dòng reservation và operation liên quan nếu có.
- Kho xuất, lô hoặc số serial nếu vật tư có quản lý tương ứng.
- Lượng đã rút trên màn hình, trạng thái dòng và trạng thái lệnh.
- Chứng từ vật tư gồm số chứng từ, năm và dòng; chứng từ kế toán liên quan.

Tách lần xuất theo kế hoạch khỏi lần xuất ngoài kế hoạch. Không ghép hai dòng chỉ vì cùng mã vật tư. Các dòng khác reservation, kho, lô hoặc lệnh có thể phản ánh trách nhiệm khác nhau.

### Bước 2: Xác minh xuất gộp

Truy từ dòng phụ tùng của PM-22 sang chứng từ xuất. Đối chiếu lượng 2 chiếc, đơn giá mẫu và đối tượng chịu chi phí PM-22. Với cấu hình chuẩn thường gặp, xuất cho lệnh dùng loại di chuyển 261; kiểm tra loại thực tế và quy tắc của hệ thống, không chỉ tìm mọi dòng mang số 261.

Xác minh lần xuất có đúng tham chiếu order/reservation và làm thay đổi đúng dòng dự trữ. Nếu lệnh hiện chi phí nhưng reservation chưa ghi rút, kiểm tra khả năng lần xuất bị ghi ngoài kế hoạch trước khi cho phép cấp tiếp.

### Bước 3: Đếm và xác định bản chất chiếc trả

Bộ phận bảo trì xác nhận một chiếc đã dùng và một chiếc chưa dùng. Kho kiểm đếm chiếc trả, đối chiếu vật tư, lô/serial nếu áp dụng và điều kiện chấp nhận nhập kho.

Phân biệt:

| Tình huống | Cách xử lý về bản chất |
|---|---|
| Đã xuất đúng 2, dùng 1, trả 1 | Ghi nhận trả một phần 1 chiếc, giữ lịch sử xuất 2 |
| Lần xuất 2 ghi nhầm, hàng chưa thực sự được cấp | Sửa bằng nghiệp vụ đảo/hủy thích hợp với chứng từ sai |
| Hàng hỏng hoặc không đủ điều kiện sử dụng | Theo luồng xử lý chất lượng/phế liệu được duyệt, không tự đưa vào tồn khả dụng |
| Chỉ bỏ một nhu cầu chưa từng xuất | Kết thúc nhu cầu, không tạo chứng từ trả hàng tưởng tượng |

Nhánh chính là hàng đã xuất đúng và trả một phần. Không đảo cả 2 chiếc rồi bỏ qua chiếc đã dùng chỉ để làm màn hình hết chênh lệch.

### Bước 4: Kiểm tra hoặc ghi trả đúng tham chiếu

Nếu phiếu trả đã được ghi, chỉ kiểm tra, không ghi thêm. Nếu chưa ghi và được giao thực hành, chọn nghiệp vụ trả/đảo xuất phù hợp trong ứng dụng của hệ thống mẫu, tham chiếu chứng từ xuất hoặc reservation khi được hỗ trợ; kiểm tra lượng đề xuất và chỉ trả 1 chiếc.

Loại di chuyển chuẩn thường gặp cho trả/đảo xuất cho lệnh là 262 hoặc loại tương đương đã cấu hình. Đây không phải nhận mua hàng mới hoặc trả nhà cung cấp. SAP có tài liệu minh họa trả reservation bằng 262; cần kiểm tra quy tắc của phiên bản đang dùng. [SAP Help: Create Material Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3f57e7df4a114edabffe8b2d581a59ed/8bb0d08295044ee3af444b4f2a6e4457.html?locale=en-US)

Sau ghi nhận, kiểm tra đồng thời:

1. Có chứng từ vật tư hợp lệ cho 1 chiếc trả.
2. Tồn ở đúng nơi nhận tăng tương ứng; tình trạng tồn phù hợp kết quả kiểm tra.
3. Chi phí vật tư PM-22 giảm theo giá trị chiếc trả.
4. Lượng đã rút ròng và trạng thái reservation phản ánh đúng diễn biến.

Nếu trả không tham chiếu chứng từ xuất hoặc reservation, việc cập nhật reservation có thể không như mong đợi. Phải truy lại liên kết và kết quả thực tế, không chỉ nhìn tồn đã tăng. [SAP Help: Reversing a Planned Goods Issue](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/9564bd534f22b44ce10000000a174cb4.html)

### Bước 5: Kết thúc nhu cầu không còn dùng

Sau trả, kiểm tra liệu dòng đang yêu cầu cấp tiếp hay không. Phần việc đã kết thúc, không phát sinh nhu cầu dùng chiếc thay thế; vì vậy một lượng mở do trả lại không được trở thành lệnh lấy hàng mới ngoài ý muốn.

Xử lý qua chức năng của lệnh và quy trình được phê duyệt: đánh dấu kết thúc cấp phát hoặc kết thúc nhu cầu tương ứng; nếu quy trình yêu cầu điều chỉnh kế hoạch, lưu dấu vết phê duyệt. Đối với reservation do lệnh sinh, dùng cơ chế của lệnh thay vì mặc định sửa như một reservation thủ công.

Không bắt buộc ép số lượng kế hoạch lịch sử từ 2 thành 1. Cần giữ được bằng chứng ban đầu đặt trước 2, xuất 2 và trả 1, đồng thời chứng minh **không còn nhu cầu cấp mới**. Không sửa trực tiếp bảng dữ liệu SAP.

### Bước 6: Phân biệt hoàn tất kỹ thuật với đóng nghiệp vụ

Technical Completion, thường có trạng thái TECO, xử lý phần nhu cầu logistics còn mở. Trong quy trình PM được SAP mô tả, các reservation được giải phóng khi hoàn tất kỹ thuật; lệnh vẫn có thể nhận chi phí đến sau. Trạng thái này không thay thế chứng từ trả hàng thật. [SAP Help: Technical Completion of an Order](https://help.sap.com/doc/b183ce53118d4308e10000000a174cb4/700_SFIN3E%20006/en-US/bac9b65334e6b54ce10000000a174cb4.html)

Ưu tiên kiểm đếm và xử lý trả phụ tùng trước khi chốt kỹ thuật. Nếu lệnh đã TECO, không mặc định mọi nghiệp vụ trả đều bị chặn hoặc đều được phép: kiểm tra trạng thái, quyền và chức năng của hệ thống mẫu. Nếu bị chặn, ghi nhận ngoại lệ để xử lý đúng thẩm quyền, không dùng một lệnh khác nhận trả thay.

Theo đề, dịch vụ 250.000 đồng được xác nhận sau hoàn tất kỹ thuật nhưng trước đóng nghiệp vụ. Chờ đủ khoản này, kiểm tra hóa đơn và thực hiện đối chiếu chi phí trước quyết toán cuối. TECO không đồng nghĩa chi phí đã đầy đủ hoặc số dư đã bằng không. Quy trình SAP phân biệt hoàn tất kỹ thuật với bước quyết toán chuyển chi phí đến đối tượng nhận. [SAP Help: Technically Complete Maintenance Order](https://help.sap.com/docs/s4hana-cloud-best-practices/improvement-maintenance-4vt-eg/technically-complete-maintenance-order?locale=en-US&state=PRODUCTION&version=2608)

## 6. Tự đối chiếu lời giải PM-22

### 6.1. Số lượng và tồn kho

| Chỉ tiêu | Kết quả | Căn cứ |
|---|---:|---|
| Đặt trước ban đầu | 2 chiếc | Dòng kế hoạch của PM-22 |
| Xuất gộp | 2 chiếc | Chứng từ xuất |
| Trả gộp | 1 chiếc | Chứng từ trả liên kết |
| Xuất ròng | 1 chiếc | 2 − 1 |
| Đã dùng | 1 chiếc | Xác nhận hiện trường |
| Còn giữ tại hiện trường | 0 chiếc | 2 = 1 dùng + 1 trả |
| Biến động tồn kho | Giảm ròng 1 chiếc | −2 + 1 |
| Nhu cầu cấp tiếp khi kết thúc | 0 chiếc | Dòng nhu cầu đã được kết thúc đúng quy trình |

Nếu tồn đầu kỳ là `T0` và không có giao dịch nào khác trong phạm vi đo, tồn cuối bằng `T0 - 1`. Không kết luận tồn cuối là 1 chiếc vì đề không cho tồn đầu kỳ.

Ngay sau lần trả, nếu dòng còn hiệu lực với kế hoạch 2 và lượng đã rút ròng 1, phần lượng chênh là 1. Chiếc đã trả về kho và một chiếc nhu cầu có thể mở lại là **cùng một diễn biến**, không phải hai chiếc thất lạc. Sau xử lý kết thúc, nhu cầu hoạt động phải hết; lịch sử tiêu hao ròng vẫn là 1.

### 6.2. Chi phí vật tư và quan hệ kế toán

Các hướng ghi nhận dưới đây diễn giải bản chất, không ấn định số tài khoản kế toán:

| Nghiệp vụ | Tồn kho về giá trị | Chi phí vật tư của PM-22 |
|---|---:|---:|
| Đặt trước 2 chiếc | Không đổi | Chưa phát sinh chi phí thực tế chỉ từ đặt trước |
| Xuất 2 × 150.000 | Giảm 300.000 | Tăng 300.000 |
| Trả 1 × 150.000 | Tăng 150.000 | Giảm 150.000 |
| Kết quả ròng | Giảm 150.000 | Còn 150.000 |

Xuất kho thường ghi giảm giá trị tồn và ghi nhận chi phí gắn với lệnh; trả lại đảo chiều phần tương ứng. Tài khoản và giá trị thực tế phụ thuộc định giá, xác định tài khoản và kỳ ghi sổ. Trong bài, đơn giá cố định nên giá trị trả là 150.000 đồng; ngoài bài phải đọc chứng từ kế toán thay vì tự áp giá kế hoạch.

### 6.3. Tổng chi phí cuối và quyết toán

```text
Vật tư ròng       = (2 - 1) × 150.000 = 150.000 đồng
Công nội bộ       = 1,5 × 200.000     = 300.000 đồng
Dịch vụ           =                     250.000 đồng
Tổng chi phí      =                     700.000 đồng
Chuyển sang CC-01 =                     700.000 đồng
Số dư PM-22 sau quyết toán đủ          =       0 đồng
```

Ba điểm không được tính trùng:

- 30 phút chuẩn bị nằm trong 1,5 giờ công, không cộng thành 2 giờ. Một giờ dừng máy không phải tổng giờ công.
- Nếu chi phí dịch vụ đã được ghi khi nghiệm thu, hóa đơn khớp không làm tăng chi phí lần nữa.
- Quyết toán 700.000 sang CC-01 là chuyển chi phí đã tập hợp trên PM-22, không phải tạo thêm 700.000 chi phí bảo trì. Không cộng vào MO-06.

Nếu chưa nhận khoản dịch vụ, số đã tập hợp có thể chỉ là 450.000 đồng. Đây chưa phải tổng cuối của đề; không đóng hồ sơ chỉ vì vật tư đã khớp.

## 7. Phép thử lỗi cần có

Thực hiện mỗi phép thử trên trạng thái khôi phục riêng, không cộng dồn các lần thử.

| Phép thử | Dấu hiệu cần phát hiện | Tiêu chí xử lý đạt |
|---|---|---|
| Kho nhận lại một chiếc nhưng chưa ghi phiếu | Hàng thực tế tăng, SAP vẫn còn xuất ròng 2 | Hoàn thiện đúng chứng từ, xuất ròng về 1 và chi phí vật tư còn 150.000 |
| Ghi trả một chiếc vào lệnh khác | Tổng tồn có vẻ đúng nhưng chi phí PM-22 không giảm đúng | Truy đúng dòng sai, sửa qua nghiệp vụ hợp lệ, đối chiếu lại cả hai lệnh |
| Ghi trả không nối với reservation | Tồn tăng nhưng lượng rút của dòng kế hoạch không khớp | Giải thích và xử lý liên kết, không cấp tiếp chỉ vì màn hình còn mở |
| Trả xong nhưng nhu cầu mở lại một chiếc | Có đề xuất cấp thêm dù việc đã xong | Kết thúc nhu cầu sau trả; không tạo thêm phiếu xuất |
| Cố trả cả hai dù một chiếc đã dùng | Chi phí vật tư bị xóa sạch và tồn tăng quá mức | Không chấp nhận; chỉ ghi chiếc thực sự trả |
| Gửi lại cùng yêu cầu trả một chiếc | Nguy cơ xuất ròng thành 0, tồn tăng thêm sai 1 | Kiểm tra tham chiếu đã xử lý; không tạo chứng từ lần hai |
| Chỉ đặt TECO, không ghi chiếc trả | Trạng thái đẹp nhưng tồn và chi phí vẫn sai | Bổ sung xử lý vật tư có bằng chứng, không dùng trạng thái thay giao dịch |
| Chốt khi thiếu dịch vụ | Chi phí cuối chỉ có 450.000 | Giữ phần tài chính chưa hoàn tất đến khi đủ 250.000 dịch vụ |

Chống ghi trùng là yêu cầu kiểm soát của bài, không phải khẳng định mọi màn hình SAP tự chặn nhập lại. Một số luồng có thể cho tạo chứng từ mới cùng nội dung. Dùng danh sách yêu cầu đã xử lý và khóa tham chiếu nghiệp vụ phù hợp, kiểm tra chứng từ đích trước khi thử lại.

Ví dụ khóa đối chiếu cho một yêu cầu trả gồm: lệnh, số/năm/dòng chứng từ xuất, vật tư, lượng trả, đơn vị và tham chiếu phiếu trả. Không coi số chứng từ mới do hệ thống sinh là bằng chứng rằng nghiệp vụ mới chưa từng được thực hiện.

## 8. Bộ bằng chứng và tiêu chí nghiệm thu

Bộ hồ sơ tối thiểu nên có:

1. Ảnh hoặc bản xuất dòng component/reservation trước điều chỉnh, với kế hoạch 2 chiếc.
2. Chuỗi chứng từ xuất 2, trả 1, kể cả số năm và dòng, cùng lệnh và tham chiếu liên quan.
3. Xác nhận một chiếc đã dùng, một chiếc đã trả, không còn phụ tùng giữ ngoài kho.
4. Đối chiếu biến động kho giảm ròng 1 và chi phí vật tư còn 150.000 đồng.
5. Bằng chứng trạng thái dòng không còn nhu cầu cấp mới sau trả và kết thúc công việc.
6. Dòng công 300.000, dịch vụ 250.000 và bảng tổng chi phí 700.000.
7. Quy tắc quyết toán sang CC-01, chứng từ quyết toán và số dư PM-22 bằng 0 sau xử lý đủ.
8. Kết quả thử yêu cầu trả lặp không làm tăng tồn hoặc giảm chi phí lần nữa.

Một kết luận đạt có thể viết:

> PM-22 đã đặt trước 2 chiếc, xuất 2 và trả 1 theo chuỗi chứng từ liên kết. Tiêu hao ròng 1 chiếc, vật tư ròng 150.000 đồng, không còn phụ tùng giữ tại hiện trường hoặc nhu cầu cấp mới. Tổng chi phí bảo trì 700.000 đồng đã được đối chiếu và chuyển sang CC-01; số dư lệnh bằng 0. Không đưa chi phí này vào MO-06.

Chỉ dùng kết luận này khi có đủ bằng chứng. Nếu mới hoàn tất kỹ thuật hoặc còn chờ dịch vụ, phải ghi rõ phần còn mở thay vì báo đã đóng toàn bộ.

## 9. Câu hỏi củng cố

1. Vì sao dự trữ 2 chiếc không phải là chi phí vật tư thực tế 300.000 đồng?
2. Sau trả một chiếc, vì sao dòng dự trữ có thể xuất hiện lại lượng cần cấp một chiếc?
3. Tồn tổng đã đúng nhưng reservation và PM-22 chưa đúng thì có được chấp nhận không?
4. Vì sao không đảo toàn bộ lần xuất 2 chiếc khi chỉ một chiếc được trả?
5. Khi chi phí PM-22 bằng 0 sau quyết toán, có thể kết luận thiết bị không phát sinh chi phí bảo trì không?

**Gợi ý tự kiểm:** Đặt trước là kế hoạch; trả có thể tái mở nhu cầu; phải khớp cả kho, reservation và lệnh; chiếc đã dùng vẫn phải chịu chi phí; số dư lệnh bằng 0 do chi phí đã chuyển sang CC-01, không phải chi phí biến mất.
