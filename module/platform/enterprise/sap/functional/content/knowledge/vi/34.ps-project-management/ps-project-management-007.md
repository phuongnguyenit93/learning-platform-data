# Đối chiếu cam kết còn mở khi dịch vụ được nghiệm thu một phần rồi đóng đơn mua

## 1. Mục tiêu và phạm vi

Một đơn mua dịch vụ đã nghiệm thu một phần có thể vẫn giữ ngân sách cho phần chưa thực hiện. Đóng phần còn lại đúng cách phải giải phóng **cam kết chưa sử dụng**, không làm mất chi phí của phần đã nghiệm thu.

Bài học thuộc quản lý dự án SAP PS, nối dữ liệu mua hàng MM với chi phí CO và chứng từ FI. Sau bài này, người học cần:

- Truy từ cam kết trên WBS về đúng đơn mua, dòng dịch vụ và phân bổ đối tượng chịu phí.
- Phân biệt dịch vụ mới nhập với dịch vụ đã được chấp nhận.
- Chứng minh phần nghiệm thu chuyển từ cam kết sang thực chi theo phương án mô phỏng đã chọn.
- Kiểm chứng việc đóng phần chưa thực hiện bằng biến động cam kết và ngân sách khả dụng.
- Tách đóng đơn mua khỏi thanh toán nhà cung cấp, quyết toán WBS và thu tiền khách hàng.

**Phạm vi tình huống:** dùng riêng bản sao kiểm soát WBS của DV-07, dự án PS-07, WBS-20. Không cộng giao dịch thử này vào báo cáo doanh thu, chi phí và lãi gộp hai kỳ của hợp đồng HD-07. Bài này xét nghiệm thu dịch vụ **mua từ nhà cung cấp**, không phải AC-06 hoặc AC-07 là nghiệm thu của khách hàng.

## 2. Hiểu đúng các đối tượng trước khi đối chiếu

### 2.1. Bốn con số không được dùng thay nhau

| Đại lượng | Câu hỏi nó trả lời | Không được hiểu là |
|---|---|---|
| Giá trị đơn mua | Đã đặt mua phạm vi nào, với giá trị bao nhiêu? | Cam kết còn mở ở mọi thời điểm |
| Cam kết còn mở | Bao nhiêu giá trị dự kiến còn giữ chỗ cho phần mua chưa chuyển thành thực chi hoặc chưa giải phóng? | Công nợ nhà cung cấp |
| Thực chi trên WBS | Chi phí nào đã được ghi nhận trên đối tượng chịu phí? | Tiền đã trả |
| Ngân sách khả dụng | Trong mô hình kiểm soát đang dùng còn bao nhiêu ngân sách chưa bị sử dụng? | Số dư ngân hàng hoặc tiền được phép chi ngay |

SAP phân biệt cam kết yêu cầu mua và cam kết đơn mua; chi phí thực tế có thể cập nhật tại nhận hàng hoặc nhận hóa đơn tùy phương án nhận hàng có/không định giá. Chi phí đi theo đối tượng được gán, có thể là WBS hoặc hoạt động mạng. Vì vậy phải xác định đúng tuyến hạch toán trước khi so sánh. [SAP Learning: Performing the Purchasing Process](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/performing-the-purchasing-process).

Trong bài tập, dòng đơn mua được gán trực tiếp cho WBS-20. Nếu hệ thống thực hành gán qua network/activity, phải ghi rõ đối tượng trung gian và phạm vi tổng hợp lên WBS; không coi báo cáo trống ở cấp WBS trực tiếp là bằng chứng chắc chắn không có cam kết.

### 2.2. Nhập dịch vụ chưa đồng nghĩa đã nghiệm thu

Service Entry Sheet (SES) là phiếu ghi nhận dịch vụ đã thực hiện, tham chiếu đơn mua. Với quy trình dịch vụ cổ điển, bước chấp nhận SES tạo chứng từ logistics; có thể tách người nhập và người chấp nhận để kiểm soát chéo. [SAP Help: Service Acceptance](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/c01cbf53d25ab64ce10000000a174cb4.html).

Khi kiểm tra, đừng chỉ chụp màn hình “SES đã lưu”. Hồ sơ cần thể hiện trạng thái được duyệt/chấp nhận, số chứng từ theo sau, ngày hạch toán và dòng phân bổ chi phí. Một phiếu đang chờ duyệt không đủ để giải thích việc thực chi đã tăng trong nhánh mô phỏng này.

### 2.3. Chốt rõ phương án mô phỏng

Để khớp dữ kiện DV-07, bài tập chọn:

- VND, bỏ qua thuế, không có chênh lệch tỷ giá, giá hoặc số lượng.
- Ngân sách kiểm soát WBS-20 là 10 triệu đồng.
- Phần dịch vụ được chấp nhận có nhận dịch vụ định giá, làm tăng thực chi tại bước chấp nhận.
- Cam kết dịch vụ theo giá trị. Không có cam kết khác ngoài khoản 4 triệu đang xét.
- Toàn bộ thực chi và cam kết trong bài đều thuộc phạm vi ngân sách kiểm soát; không có khoản loại trừ, ngân sách cấp khác hoặc giới hạn năm làm thay đổi phép tính.
- Chưa chạy quyết toán chi phí trong ba ảnh chụp đối chiếu.

SAP mô tả cam kết đơn mua dịch vụ được theo dõi theo giá trị; giảm cam kết có thể theo nhận hàng hoặc hóa đơn, và có cơ chế đóng phần còn lại. Đây là lý do phải kiểm tra thiết lập của dòng đơn mua, không mặc định mọi hệ thống giảm cam kết ngay khi nhập SES. [SAP Help: Reducing Purchase Order Commitments to Zero](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/1b7cd0531d8b4208e10000000a174cb4-1211.html).

Nếu môi trường dùng nhận dịch vụ không định giá, hãy ghi lại điểm cập nhật thực chi thực tế và bổ sung bước hóa đơn phù hợp để đạt trạng thái so sánh. Không tự tạo bút toán chi phí thủ công chỉ để ép báo cáo giống đáp án. Khi không có hệ thống tương ứng, dùng bảng sự kiện mô phỏng, ghi rõ “không phát sinh chứng từ SAP thật”.

## 3. Đề thực hành DV-07

### 3.1. Dữ liệu đầu vào

Sử dụng bản sao kiểm soát ngân sách của PS-07, WBS-20:

| Dữ kiện | Giá trị |
|---|---:|
| Ngân sách WBS-20 | 10.000.000 đồng |
| Thực chi ban đầu | 3.600.000 đồng |
| Cam kết mở của đơn mua dịch vụ | 4.000.000 đồng |
| Dịch vụ được nghiệm thu trong lượt thử | 1.500.000 đồng |
| Phần còn lại | Không tiếp tục thực hiện; có quyết định đóng phần chưa thực hiện |

Để trình bày hồ sơ, có thể đặt nhãn **PO-SIM-07/10** cho dòng đơn mua 4 triệu và **SES-SIM-07** cho phiếu nghiệm thu 1,5 triệu. Đây chỉ là nhãn minh họa của bài học; nếu thực hành trên hệ thống, dùng số chứng từ do hệ thống cấp.

Hai phép thử đơn bổ sung 2 triệu và 3 triệu của DV-07 là các lượt riêng. Khôi phục trạng thái ban đầu trước bài này; không mang đơn thử hoặc cam kết từ các lượt đó sang.

### 3.2. Yêu cầu người học tự làm

Lập ba ảnh chụp theo thứ tự, không gán thêm ngày giao dịch ngoài dữ liệu được cung cấp:

1. **M0:** trước nghiệm thu.
2. **M1:** sau khi chấp nhận dịch vụ 1,5 triệu, phần còn lại vẫn được dự kiến tiếp tục mua.
3. **M2:** sau khi đóng phần chưa thực hiện.

Mỗi ảnh chụp phải có cùng WBS, phạm vi báo cáo và đồng tiền. Tính riêng:

- Thực chi, cam kết mở, tổng giá trị đang sử dụng ngân sách và số khả dụng.
- Phần nào đã chuyển thành thực chi, phần nào chỉ được giải phóng.
- Chênh lệch giữa giá trị cam kết trên PS và phần còn mở theo lịch sử đơn mua.

Giải thích tại sao M1 chưa được kết luận “đã đóng đơn” và tại sao M2 không được ghi giảm chi phí của dịch vụ đã nhận.

> Hãy hoàn thành bảng của mình trước khi xem phần tự đối chiếu ở mục 5.

## 4. Quy trình đối chiếu và bộ bằng chứng

### Bước 1. Khóa phạm vi và lập đường truy vết

Trước khi thử, lưu bộ lọc và dữ liệu M0. Khóa truy vết tối thiểu gồm:

```text
Bản sao thử nghiệm
  → PS-07 / WBS-20
  → đơn mua / dòng đơn mua / dòng phân bổ
  → SES / dòng dịch vụ
  → chứng từ nhận dịch vụ
  → chứng từ kế toán, nếu có
```

Ghi năm/kỳ hạch toán, thời điểm lấy báo cáo theo giờ Việt Nam, loại tiền và đơn vị trình bày. “4.000.000 đồng” phải được quy về “4 triệu” trước khi so với bảng tính theo triệu. Lưu riêng ngày thực hiện dịch vụ và ngày hạch toán nếu chúng khác nhau.

Đối chiếu hai cấp:

| Cấp | Dữ liệu cần giữ | Mục đích |
|---|---|---|
| Đơn mua | Giá trị, phân bổ WBS, lịch sử SES/nhận dịch vụ/hóa đơn, trạng thái dòng | Giải thích nguồn phát sinh và phần còn phải thực hiện |
| PS/CO | Chi tiết cam kết, chi tiết thực chi, báo cáo ngân sách | Kiểm tra tác động trên đối tượng chịu phí |

Trong môi trường SAP GUI có hỗ trợ, CJI5 là một điểm xem cam kết dự án; SAP cũng có tài liệu về tình huống SES làm giá trị tại CJI5 không như kỳ vọng. Không suy từ một báo cáo tổng hợp sang nguyên nhân khi chưa truy dòng nguồn. [SAP KBA 2621760: Incorrect SES commitment values in already posted POs](https://userapps.support.sap.com/sap/support/knowledge/en/2621760).

Tên ứng dụng và quyền truy cập thay đổi theo phiên bản. Có thể dùng báo cáo Fiori tương đương nếu thấy được cùng đối tượng, dòng tham chiếu và giá trị. Không cần tìm mọi mã giao dịch để hoàn thành phép đối chiếu.

### Bước 2. Kiểm chứng trạng thái ban đầu

Người phụ trách mua hàng và kiểm soát chi phí cùng xác nhận:

- Dòng 4 triệu thực sự thuộc WBS-20, không phải WBS-10 hay dự án khác.
- Khoản này là cam kết còn mở, chưa bao gồm phần đã được chuyển thành thực chi ở lượt trước.
- Không có SES chờ xử lý, phiếu bị đảo hoặc hóa đơn chưa cập nhật làm sai ảnh chụp M0.
- Nếu có yêu cầu mua nguồn, không cộng lại giá trị đã được chuyển sang đơn mua như hai nhu cầu độc lập.
- Tổng thực chi 3,6 triệu có đường truy vết riêng; không coi nó là giá trị đã nghiệm thu của chính dòng đơn mua 4 triệu.

Tại bước này chưa đóng dòng, chưa đánh dấu nghiệm thu cuối cùng và chưa điều chỉnh ngân sách.

### Bước 3. Nghiệm thu một phần và kiểm tra M1

Ghi đúng dịch vụ đã thực hiện trị giá 1,5 triệu, tham chiếu dòng đơn mua đang xét. Người có thẩm quyền chấp nhận đúng phần đó. Trong lượt M1, **chưa chọn dấu kết thúc dịch vụ**, vì mục tiêu là quan sát phần cam kết còn lại trước khi đóng.

Sau cập nhật, thu bằng chứng:

1. SES được chấp nhận, không chỉ được tạo.
2. Chứng từ nhận dịch vụ tham chiếu đúng SES và đơn mua.
3. Chi phí mới gán đúng WBS-20.
4. Cam kết còn lại có thể giải thích từ phần đơn mua chưa thực hiện.
5. Không có lần chấp nhận hoặc bút toán thứ hai cho cùng dịch vụ.

Minh họa định khoản cho **phương án nhận dịch vụ định giá đã chọn**, không phải hướng dẫn tài khoản áp dụng cho mọi doanh nghiệp:

```text
Chấp nhận dịch vụ 1,5 triệu:
  Nợ chi phí dịch vụ, gán WBS-20       1,5
  Có tài khoản đối ứng nhận hàng/
     hóa đơn (GR/IR)                 1,5
```

Cam kết giảm là cập nhật quản trị của quá trình mua hàng; không ghi thêm một bút toán “giảm cam kết” vào tài khoản chi phí. Khi xử lý hóa đơn cùng giá trị sau đó trong phương án này, cần kiểm tra thanh toán bù trừ GR/IR và công nợ nhà cung cấp, không ghi lại 1,5 triệu chi phí lần thứ hai.

### Bước 4. Xác nhận không còn mua phần chưa thực hiện

Đóng phần còn lại chỉ hợp lý khi người có thẩm quyền xác nhận phạm vi chưa thực hiện sẽ không tiếp tục được cung cấp và đã xử lý các nghĩa vụ liên quan. Bộ hồ sơ thử cần ghi lý do, phạm vi bỏ, giá trị còn lại và người duyệt.

Không làm các việc sau để ép cam kết về 0:

- Nghiệm thu khống phần dịch vụ chưa làm.
- Đảo phần 1,5 triệu đã được nhận đúng.
- Xóa lịch sử đơn mua hoặc sửa trực tiếp dữ liệu tổng hợp.
- Dùng quyết toán WBS để che phần mua còn mở.
- Đánh dấu hóa đơn cuối cùng khi thực tế vẫn còn hóa đơn dự kiến.

“Đóng đơn mua” trong bài có nghĩa là kết thúc **phần cung cấp chưa thực hiện của dòng liên quan**, không khẳng định mọi dòng khác của đơn hoặc mọi nghĩa vụ tài chính đã hoàn tất.

### Bước 5. Chọn cơ chế đóng phù hợp với giải pháp

| Trường hợp | Hành động cần kiểm chứng | Không được suy diễn |
|---|---|---|
| Dịch vụ cổ điển | Xem cơ chế Final Entry và trạng thái hoàn tất cung cấp của dòng đơn mua theo phiên bản đang dùng | Có cùng màn hình hoặc cùng hành vi với Lean Services |
| Lean Services có chức năng tương ứng | Kiểm tra Final Entry của SES và Delivery Completed của dòng tham chiếu sau phê duyệt | Một SES bất kỳ được duyệt đều đóng toàn bộ đơn |
| Không còn nhận hóa đơn theo xác nhận nghiệp vụ | Xem điều kiện áp dụng Final Invoice trong quy trình hóa đơn đang dùng | Final Invoice thay thế quyết định ngừng cung cấp |
| Không có môi trường hỗ trợ | Mô phỏng sự kiện giải phóng trên sổ kiểm chứng, nêu rõ thiếu chức năng thật | Đã kiểm thử thành công cơ chế SAP |

Với Lean Services được SAP mô tả, Final Entry chỉ ra SES cuối của dòng đơn mua; sau phê duyệt, Delivery Completed được cập nhật. Các SES đã tạo trước đó vẫn có thể được hoàn thành, nên cần rà cả phiếu đang tồn tại. [SAP Learning: Carrying out Procurement of Services Process Steps](https://learning.sap.com/courses/detailing-service-purchasing-and-recording/carrying-out-procurement-of-services-process-steps_d7e7ed75-95a3-4392-a4eb-ef66728bdad7).

Đối với nhánh M1 đã nghiệm thu xong, chọn cách cập nhật kết thúc cung cấp được phiên bản hỗ trợ; không tạo SES mới 2,5 triệu để “đóng cho đủ”. Nếu muốn thử Final Entry ngay trên SES 1,5 triệu, phải dùng lượt riêng hoặc khôi phục bản sao, vì khi đó trạng thái sau phê duyệt có thể đi thẳng tới kết quả đóng.

Final Invoice có tác động riêng đến cam kết trong một số quy trình dịch vụ; SAP nêu cụ thể trường hợp không dùng kiểm tra hóa đơn dựa trên dịch vụ. Không áp dụng máy móc cho mọi loại PO. [SAP Help: Partial Invoices for Service Purchase Orders](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/e96eb6531de6b64ce10000000a174cb4.html).

### Bước 6. Đọc lại M2, không chỉ xem dấu trạng thái

Sau khi lưu và xử lý cập nhật, chạy lại đúng báo cáo và bộ lọc M0/M1. Truy từng dòng để chứng minh:

- Cam kết của phần không tiếp tục mua đã được giải phóng.
- Thực chi của phần được chấp nhận vẫn được giữ.
- Giá trị khả dụng tăng đúng phần giải phóng, không phải toàn bộ giá trị ban đầu của đơn mua.
- Lịch sử vẫn phân biệt phần đã thực hiện và phần kết thúc không thực hiện.
- Không có cam kết khác bị mất khỏi báo cáo do đổi bộ lọc.
- Nếu vẫn có hóa đơn hoặc công nợ nhà cung cấp cần xử lý, chúng được theo dõi riêng.

Không coi dấu hoàn tất là khóa tuyệt đối cho mọi giao dịch tiếp theo. SAP mô tả trường hợp vẫn có thể nhận thêm sau Delivery Completed; Final Invoice cũng không tự ngăn mọi hóa đơn tiếp theo. Khi cần ngăn phát sinh sau đóng, phải kiểm thử quy tắc, phân quyền và cấu hình của đúng môi trường. [SAP Help: Underdeliveries, Overdeliveries, and Final Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/af63bd534f22b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002), [SAP Help: Final Invoice Indicator](https://help.sap.com/docs/BI_CONTENT_747/45e4eda3753c458ead20c81f77c55921/726f88537cb83d58e10000000a174cb4.html).

## 5. Tự đối chiếu kết quả

### 5.1. Công thức trong mô hình DV-07

Đơn vị dưới đây là **triệu đồng**:

```text
Giá trị đang sử dụng ngân sách = Thực chi + Cam kết mở
Khả dụng = Ngân sách kiểm soát − Giá trị đang sử dụng ngân sách

Cam kết cuối = Cam kết đầu
             + Cam kết phát sinh thêm
             − Phần chuyển sang thực chi
             − Phần giải phóng do không tiếp tục thực hiện
```

Đây là công thức kiểm chứng của mô hình đơn giản đã khai báo, không phải cách thay thế mọi chỉ tiêu assigned value trong mọi cấu hình SAP.

### 5.2. Ba trạng thái chuẩn

| Chỉ tiêu | M0: ban đầu | M1: nghiệm thu 1,5 | M2: đóng phần còn lại |
|---|---:|---:|---:|
| Ngân sách | 10 | 10 | 10 |
| Thực chi | 3,6 | 5,1 | 5,1 |
| Cam kết mở | 4 | 2,5 | 0 |
| Tổng sử dụng ngân sách | 7,6 | 7,6 | 5,1 |
| Khả dụng | 2,4 | 2,4 | 4,9 |
| Tỷ lệ sử dụng | 76% | 76% | 51% |

**Từ M0 sang M1:**

- Thực chi tăng: 5,1 − 3,6 = 1,5.
- Cam kết giảm: 4 − 2,5 = 1,5.
- Tổng sử dụng không đổi: +1,5 − 1,5 = 0.
- Nghiệm thu chưa tạo thêm 1,5 triệu ngân sách khả dụng, vì giá trị chỉ đổi từ dự kiến sang thực tế.

**Từ M1 sang M2:**

- Thực chi không đổi: 5,1 − 5,1 = 0.
- Cam kết giảm thêm 2,5, về 0.
- Khả dụng tăng 2,5, từ 2,4 lên 4,9.
- Không có “thu nhập 2,5 triệu” hay khoản giảm chi phí tương ứng.

Cầu nối toàn bộ dòng đơn mua:

```text
4,0 ban đầu = 1,5 đã thực hiện + 2,5 chưa thực hiện được giải phóng
4,0 − 1,5 − 2,5 = 0 cam kết còn mở

3,6 thực chi ban đầu + 1,5 dịch vụ nhận thêm = 5,1 thực chi
10,0 − 5,1 − 0 = 4,9 khả dụng
```

Không cộng số dư cam kết M0 + M1 + M2; chúng là ba ảnh chụp của cùng một quá trình. Tương tự, 3,6 và 5,1 không phải hai khoản thực chi độc lập để cộng thành 8,7.

### 5.3. Chứng minh không nhầm với công nợ

Trong phương án minh họa, có thể đã nhận dịch vụ 1,5 triệu nhưng chưa nhận hóa đơn. Khi đó chi phí đã tăng, song công nợ nhà cung cấp chưa nhất thiết phát sinh ở đúng cùng bước. Ngược lại, cam kết đã về 0 không chứng minh hóa đơn đã được thanh toán.

Phải thu của KH-07 thuộc luồng bán dịch vụ là một đối tượng khác. Việc đóng dòng mua của WBS-20 không được tự động xóa khoản phải thu còn mở, thay đổi hóa đơn khách hàng hay tính lại doanh thu của hợp đồng HD-07.

## 6. Khi kết quả không khớp

| Hiện tượng | Khả năng cần kiểm tra | Bằng chứng để kết luận |
|---|---|---|
| SES 1,5 đã lưu nhưng thực chi chưa tăng | Chưa chấp nhận; nhận dịch vụ không định giá; cập nhật chưa hoàn tất | Trạng thái SES, chứng từ theo sau, thiết lập dòng PO và nhật ký cập nhật |
| Thực chi tăng 1,5 nhưng cam kết vẫn là 4 | Sai phạm vi, khác thời điểm hoặc cập nhật cam kết không đúng kỳ vọng | Chi tiết cùng PO/dòng/phân bổ, lịch sử nhận dịch vụ, thời điểm chạy báo cáo |
| Cam kết về 0 ngay sau SES 1,5 | Đã đặt dấu kết thúc hoặc dòng có trạng thái đóng từ trước | Lịch sử thay đổi và dấu cuối trên SES/PO |
| Sau đóng vẫn còn 2,5 | Đóng nhầm dòng; thay đổi chưa lưu/phê duyệt; cơ chế đóng không phù hợp | Trạng thái được lưu, dòng nguồn của cam kết và log xử lý |
| Cam kết 0 nhưng thực chi bị giảm còn 2,6 | Có bút toán giảm chi phí 2,5 không thuộc nghiệp vụ giải phóng | Chi tiết bút toán đảo/điều chỉnh và người thực hiện |
| Sau nghiệm thu báo tổng sử dụng là 9,1 | Có thể cộng thực chi mới với cam kết cũ | Cầu nối 1,5 thực chi tăng đối ứng 1,5 cam kết giảm |
| Không thấy cam kết ở báo cáo đang xem | Sai WBS, sai đối tượng trung gian, sai loại tiền hoặc thiếu dữ liệu | Bộ lọc và đường truy vết từ PO tới đối tượng chịu phí |
| Báo cáo chi tiết và tổng hợp khác nhau | Khác phạm vi/thời điểm hoặc lỗi cập nhật thực sự | Hai bản xuất cùng bộ lọc, chứng từ nguồn và nhật ký cập nhật |

Đừng sửa dữ liệu tổng hợp, chạy tái tạo cam kết hoặc đóng toàn WBS chỉ vì một số dư chưa khớp. Trước hết phân loại: khác phạm vi, khác thời điểm, thiết lập khác giả định hay thiếu/sai cập nhật. Nếu cần hỗ trợ kỹ thuật, gửi bộ chứng từ và chênh lệch cụ thể thay vì chỉ báo “SAP sai cam kết”.

## 7. Kiểm thử chấp nhận và kết luận nghiệp vụ

### 7.1. Bộ kiểm thử tối thiểu

| Mã | Điều kiện kiểm thử | Kết quả cần chứng minh |
|---|---|---|
| T1 | Chỉ lưu SES, chưa chấp nhận | Không kết luận đã đạt M1 chỉ từ việc có số SES |
| T2 | Chấp nhận 1,5, chưa kết thúc phần còn lại | M1 có thực chi 5,1; cam kết 2,5; khả dụng 2,4 |
| T3 | Đóng phần chưa thực hiện đúng dòng | M2 có thực chi 5,1; cam kết 0; khả dụng 4,9 |
| T4 | Chạy lại cùng báo cáo khi không có giao dịch mới | Số dư không thay đổi; không phát sinh nghiệm thu lần hai |
| T5 | Kiểm tra các chứng từ hóa đơn/công nợ liên quan | Giải thích được trạng thái tài chính độc lập với cam kết |
| T6 | Trong bản sao riêng, kiểm tra giao dịch sau đóng | Ghi nhận hành vi thực tế, không mặc định dấu hoàn tất là khóa cứng |

### 7.2. Hồ sơ bàn giao đạt yêu cầu

Hồ sơ nên gồm bảng M0/M1/M2, chi tiết cam kết và thực chi, liên kết SES–PO–chứng từ theo sau, quyết định ngừng phần chưa thực hiện và lịch sử thay đổi trạng thái. Kết luận mẫu:

> Trong bản sao kiểm soát WBS của PS-07, WBS-20, nghiệm thu dịch vụ 1,5 triệu làm thực chi tăng từ 3,6 lên 5,1 triệu và cam kết giảm từ 4 xuống 2,5 triệu. Đóng phần chưa thực hiện giải phóng 2,5 triệu cam kết, không giảm thực chi. Với ngân sách 10 triệu và phạm vi giả định của bài tập, số khả dụng cuối là 4,9 triệu.

Trước khi chuyển sang đóng hoặc quyết toán WBS, còn phải xác nhận các cam kết khác, giờ bị trả và quy tắc quyết toán theo đối tượng nhận được cấu hình. Bản sao tập hợp chi phí nội bộ chuyển 100% của 5,1 triệu về CC-20 là bước thử riêng sau đó, không phải cách giải phóng 2,5 triệu cam kết mua hàng. Việc theo dõi phải thu khách hàng vẫn tiếp tục độc lập với trạng thái kỹ thuật của dự án.

**Điểm cần nhớ:** nghiệm thu một phần chuyển giá trị sang thực chi; ngừng mua phần còn lại mới giải phóng cam kết chưa sử dụng. Kết luận đúng phải được chứng minh bằng số dư và chứng từ cùng phạm vi, không chỉ bằng một dấu “đã đóng”.

