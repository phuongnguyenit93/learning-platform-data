# Cấu hình ngân sách, availability control và trạng thái cho phép phát sinh giao dịch theo cấp WBS

## 1. Mục tiêu và phạm vi

Trong chương **Quản lý dự án SAP PS**, bài này thuộc phạm vi SAP_FUNCTIONAL: cấu hình và kiểm chứng nghiệp vụ, rồi đối chiếu giữa cấu trúc dự án, mua hàng, chi phí CO và chứng từ FI. Trọng tâm là trả lời ba câu hỏi khác nhau:

1. **Ngân sách nào đang được bảo vệ?**
2. **Giao dịch mới làm mức sử dụng tăng bao nhiêu và có bị chặn không?**
3. **WBS hiện có được phép thực hiện loại giao dịch đó không?**

Sau bài học, người học có thể lập thiết kế ngân sách theo WBS, chọn cơ sở kiểm soát, xây ngưỡng cảnh báo/chặn và ghi bằng chứng kiểm thử. Đồng thời, phải giải thích được vì sao còn ngân sách nhưng không lập được đơn mua, hoặc số dư quyết toán bằng 0 nhưng ngân sách đã dùng không trở lại bằng 0.

**Phạm vi hệ thống:** cơ chế ngân sách PS cổ điển trong SAP S/4HANA On-Premise/Private Edition. Tên màn hình, quyền và chức năng tùy phiên bản. Không áp dụng nguyên xi cấu hình này cho Enterprise Projects của Public Edition. Các bước dưới đây là hướng dẫn cho bản sao đào tạo, không phải thao tác trên hệ thống vận hành.

## 2. Ba lớp kiểm soát không thay thế nhau

| Lớp | Câu hỏi kiểm soát | Bằng chứng cần xem |
|---|---|---|
| Ngân sách | Được phép phân bổ bao nhiêu cho phạm vi nào? | Budget profile, ngân sách hiện hành, phân bổ và release |
| Availability control, viết tắt AVC | Giao dịch đang thử có vượt hạn mức sử dụng không? | Đối tượng kiểm soát, assigned value, ngưỡng, thông báo khi lưu |
| Trạng thái | Giai đoạn hiện tại cho phép nghiệp vụ nào? | System status, user status, business transaction bị cấm/cho phép |

Quy tắc kiểm thử của bài là: giao dịch chỉ được ghi khi **tất cả điều kiện liên quan** đều đạt. Ngoài ba lớp trên, vẫn còn quyền người dùng, kỳ hạch toán, tài khoản và dữ liệu chủ. Không coi việc vượt qua một lớp là bằng chứng đã vượt qua các lớp còn lại.

Ví dụ trong PS-07: một đơn mua có thể chỉ đưa mức sử dụng WBS-20 lên 80% nhưng vẫn bị chặn vì WBS đang chờ phê duyệt. Ngược lại, WBS đã được phép thực hiện công việc vẫn phải bị AVC chặn khi đơn mới đưa mức sử dụng lên 106%. Đây là hai lỗi khác nguyên nhân, cần hai hướng xử lý khác nhau.

## 3. Đọc đúng các loại giá trị ngân sách

Các thuật ngữ sau cần được tách trên biểu mẫu kiểm thử:

| Thuật ngữ | Cách hiểu |
|---|---|
| Planned costs | Dự tính chi phí, không tự trở thành quyền chi |
| Original budget | Ngân sách gốc được nhập |
| Current budget | Ngân sách gốc sau bổ sung, hoàn trả và chuyển ngân sách |
| Distributed value | Phần ngân sách đã phân bổ xuống cấp dưới |
| Distributable value | Ngân sách hiện hành trừ phần đã phân bổ xuống |
| Budget release | Phần ngân sách hiện hành được mở sử dụng |
| Assigned value | Giá trị sử dụng do cơ chế AVC xác định |
| Available value | Phần còn khả dụng trên cùng đối tượng và cơ sở kiểm soát |

Không đồng nhất phần **chưa phân bổ** với phần **chưa sử dụng**. Đối với WBS lá không phân bổ xuống dưới, hai giá trị đầu vào đơn giản hơn, nhưng vẫn phải trừ assigned value để biết còn khả dụng. Các giá trị hiển thị phải cùng tiền tệ và cùng cấp thời gian. [SAP Help: Budget Value Display](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/0213d553088f4308e10000000a174cb4.html).

### Phân bổ ngân sách khác với mở ngân sách sử dụng

Doanh nghiệp có thể duyệt tổng ngân sách nhưng chỉ mở từng phần cho từng giai đoạn. Nếu AVC kiểm tra theo **release**, việc tăng current budget mà chưa tăng release chưa chắc giúp đơn mua qua kiểm soát. Release cũng phải nhất quán giữa cấp cha, cấp con và giữa tổng thể với năm. [SAP Help: Releasing The Budget](https://help.sap.com/docs/SAP_ERP/344eeec6ef34438dbce0a2cb90701130/ff12d553088f4308e10000000a174cb4.html).

**Không nhầm hai chữ “release”:**

- **Budget release:** giá trị tiền được mở dùng.
- **System status Released, thường hiển thị REL:** trạng thái thực hiện của đối tượng dự án.

Biên bản nghiệm thu của khách cũng không phải một trong hai loại release này. Trong hồ sơ kiểm thử, dùng ba cột riêng: “ngân sách mở dùng”, “trạng thái hệ thống”, “căn cứ nghiệm thu”.

## 4. Cấp WBS nhận chi phí và cấp WBS kiểm soát ngân sách

WBS nhận hạch toán không nhất thiết là WBS mang ngân sách. Trong cơ chế PS này, assigned value của WBS mang ngân sách có thể bao gồm chi phí và cam kết ở các WBS con **không mang ngân sách riêng**. Network hoặc order được gán cũng có thể tham gia theo quy tắc cập nhật giá trị. Doanh thu và một số khoản miễn trừ không được dùng như chi phí tiêu ngân sách. [SAP Help: Assigned Values for Projects](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/f711d553088f4308e10000000a174cb4.html).

### Cách thiết kế theo cấp

| Tình huống thiết kế | Cần làm rõ trước khi cấu hình |
|---|---|
| Chỉ một WBS cha mang ngân sách | Những WBS con nào dùng chung hạn mức? Có cho hạch toán trực tiếp lên cha không? |
| Các WBS con mang ngân sách riêng | Mỗi gói công việc được cấp bao nhiêu? Có được điều chuyển giữa các gói không? |
| WBS cha còn giữ phần chưa phân bổ | Giao dịch ghi trực tiếp lên cha sẽ dùng phần nào? |
| WBS con chưa được cấp ngân sách riêng | Trong báo cáo AVC, controlling element thực tế là WBS nào? |
| Có network/order đi kèm | Giá trị kế hoạch, thực tế và cam kết nào được đưa vào assigned value? Có nguy cơ đếm hai lần không? |

Đây là các quyết định thiết kế, không phải yêu cầu phải tạo đủ mọi loại WBS trong PS-07.

Khi kiểm tra một dòng mua hàng, ghi **cả WBS hạch toán lẫn controlling element**. Không suy rằng cứ ở cấp thấp nhất là tự có hạn mức độc lập. Chức năng hiển thị AVC có thể cho biết WBS cấp trên mang ngân sách cho WBS chưa có ngân sách. [SAP Help: Checking Whether Availability Control is Active](https://help.sap.com/docs/SAP_ERP/af00d39e5df1457d89e9e619c6b60196/d411d553088f4308e10000000a174cb4.html?version=6.06.latest).

### Hai lỗi tổng hợp cần tránh

1. **Cộng ngân sách cha với phần đã phân bổ cho con:** đây không phải hai nguồn tài trợ độc lập.
2. **Trừ chi phí đã tổng hợp ở cha thêm lần nữa tại con:** phải chọn báo cáo tổng hợp hoặc chi tiết nhất quán, không cộng cả hai.

Việc lưu ngân sách có kiểm tra tính nhất quán: phần phân bổ cấp dưới không được vượt ngân sách cấp trên; nếu có ngân sách tổng thể, tổng ngân sách năm phải phù hợp với tổng thể. Kiểm tra phân bổ này không thay thế kiểm tra sử dụng ngân sách bằng AVC. [SAP Help: Checking Budgets](https://help.sap.com/docs/SAP_ERP/344eeec6ef34438dbce0a2cb90701130/ee11d553088f4308e10000000a174cb4.html?locale=en-US).

## 5. Bản thiết kế cấu hình trước khi vào màn hình

Lập một phiếu thiết kế có ít nhất các trường sau:

| Trường | Quyết định cho bài thực hành |
|---|---|
| Đối tượng | Bản sao kiểm soát ngân sách của PS-07, tập trung WBS-20 |
| Tiền tệ | VND; bảng tính trình bày theo triệu đồng |
| Cơ sở ngân sách | Current overall budget, không dùng release trong phép thử chính |
| Ngân sách WBS-20 | 10.000.000 đồng |
| Chu kỳ | Kiểm soát tổng thể; ghi năm tài chính của giao dịch để truy vết |
| Giá trị ban đầu | Chi phí phát sinh 3.600.000; cam kết mở 4.000.000 |
| Quy tắc mô phỏng | Assigned value bằng chi phí liên quan cộng cam kết mở; không có network/order làm tăng thêm giá trị kế hoạch |
| Ngưỡng | Vượt 90%: cảnh báo; vượt 100%: lỗi chặn |
| Nhóm nghiệp vụ | Phải bao phủ đơn mua và các phát sinh chi phí thuộc phép thử |
| Trạng thái | WBS được phép thực hiện nghiệp vụ đang thử; không có user status chặn ngoài dự kiến |
| Phạm vi cách ly | Không cộng giao dịch thử vào kết quả doanh thu, chi phí của hồ sơ dịch vụ gốc |

Số 10 triệu là **ngân sách chi phí**, không phải giá bán hợp đồng. Không dùng doanh thu để bù trừ cho assigned value trong phép thử.

Các quyết định về tổng thể/năm, tiền tệ, current budget/release và activation nằm trong budget profile; tolerance limits quyết định phản ứng theo nhóm nghiệp vụ. [SAP Learning: Configuring Budgeting Functions](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/configuring-budgeting-functions).

## 6. Trình tự cấu hình và bằng chứng cần lưu

### Bước 1: Chốt cấu trúc và cách hạch toán

Trên bản sao đào tạo, xác nhận WBS-20 đúng dự án, đơn vị tổ chức và tiền tệ. Kiểm tra WBS nào là account assignment element và WBS nào mang ngân sách. Nếu có đối tượng phụ thuộc, liệt kê trước khi lấy số ban đầu.

Không tạo thêm ngân sách WBS-10 hoặc tự suy ngân sách cấp cha vì đề bài không cho các số đó. Nếu thực hành phân bổ qua cấp cha, người hướng dẫn phải cung cấp hạn mức cha và cách phân bổ trong một phép thử riêng.

### Bước 2: Chuẩn bị budget profile

Trong IMG của PS cổ điển, tìm **Project System → Costs → Budget → Maintain Budget Profile**. Chọn profile đào tạo, không sửa profile đang phục vụ giao dịch thật.

Xác nhận bằng màn hình hoặc bản xuất cấu hình:

- Cơ sở tổng thể hay theo năm.
- Kiểm tra current budget hay budget release.
- Đồng tiền kiểm soát.
- Cách kích hoạt AVC.

SAP mô tả activation type **0** là không thể kích hoạt, **1** là tự kích hoạt khi cấp ngân sách, **2** là kích hoạt nền. Với bài học, chọn cách có thể chứng minh AVC đã hoạt động trước lần thử đầu tiên; không suy rằng chỉ nhập ngân sách là mọi profile đều có AVC. [SAP Help: Basic Settings for Availability Control in Budget Profile](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/5513d553088f4308e10000000a174cb4.html?version=2023.latest).

### Bước 3: Kiểm tra profile áp dụng thực tế

Project profile có các mặc định liên quan như budget profile, settlement profile và status profile. Kiểm tra giá trị thực tế trên dự án/WBS đang dùng, thay vì chỉ chụp mặc định trong Customizing. [SAP Learning: Customizing WBS](https://learning.sap.com/courses/carrying-out-the-basic-configuration-of-sap-s-4hana-project-system/customizing-wbs).

Ghi phiên bản hệ thống, tên profile và đối tượng kiểm thử vào phiếu. Một cấu hình đúng nhưng gán nhầm dự án vẫn là kết quả kiểm thử không đạt.

### Bước 4: Thiết lập tolerance limits

Tìm **Project System → Costs → Budget → Define Tolerance Limits**. Với controlling area và budget profile của bản sao, khai báo phản ứng theo nhóm nghiệp vụ đã chọn.

| Mức dùng dự kiến trong quy tắc mẫu | Phản ứng mong muốn |
|---:|---|
| Không vượt 90% | Không phát cảnh báo vượt ngưỡng mẫu |
| Vượt 90% và không vượt 100% | Cảnh báo; chỉ lưu sau khi người thử xác nhận cảnh báo theo thiết kế |
| Vượt 100% | Lỗi; không lưu phát sinh làm vượt hạn mức |

Các mốc trên là **quy tắc bài tập**, không phải ngưỡng bắt buộc của SAP. Trong cấu hình thực tế, phải thử cả đúng mốc 90%, đúng mốc 100% và một giá trị nhỏ vượt mốc để xác nhận cách hệ thống xử lý biên, không suy từ hai ca 96% và 106%.

Kiểm tra nhóm nghiệp vụ có bao phủ chứng từ đang thử. Nếu dùng nhóm tổng quát `++`, phải biết đó là lựa chọn thiết kế; nếu tách nhóm đơn mua và phát sinh thực tế, ghi rõ từng nhóm và phản ứng. Một ngưỡng của nhóm khác không chứng minh đơn mua đã được bảo vệ. Ngưỡng khai riêng cho một nhóm có thể thay thế ngưỡng tổng quát của nhóm đó, nên phải kiểm tra cả dòng ngoại lệ. [SAP Help: Business Transaction Group](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a911d553088f4308e10000000a174cb4.html).

### Bước 5: Nhập ngân sách và kiểm tra trạng thái AVC

Nhập 10 triệu cho đúng WBS-20 theo cơ sở đã chọn, kiểm tra tính nhất quán rồi lưu. Xác nhận AVC đang active, thường thể hiện bằng system status AVAC và thông tin hiển thị trong chức năng ngân sách. Lưu cả controlling element và assigned value ban đầu.

Nếu hệ thống kiểm tra release nhưng bài thiết kế theo current budget, dừng để sửa cấu hình bản sao hoặc công bố một phép mô phỏng khác. Không âm thầm thay 10 triệu bằng một con số release khác.

### Bước 6: Đối chiếu số ban đầu

Đối chiếu chi tiết thực tế CO/FI và dòng cam kết mua hàng. Đối với bài này:

```text
Assigned value ban đầu = 3,6 + 4,0 = 7,6 triệu
Mức dùng ban đầu       = 7,6 / 10,0 = 76%
Khả dụng ban đầu       = 10,0 - 7,6 = 2,4 triệu
```

Đây là công thức rút gọn theo các giả định đã công bố. Không dùng nó làm công thức đầy đủ cho mọi dự án có order, network, phần tử miễn trừ hoặc phát sinh thống kê.

## 7. Quản lý trạng thái theo cấp WBS

System status mô tả giai đoạn vòng đời và điều khiển nghiệp vụ. Ví dụ, ở Created không được ghi chi phí thực tế; Released mở phần lớn nghiệp vụ thực hiện. User status bổ sung chi tiết kiểm soát của doanh nghiệp. [SAP Help: Status Management](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/fb76bb53707db44ce10000000a174cb4.html).

### Ma trận thiết kế user status mẫu

Các mã dưới đây do bài học đặt, **không phải mã chuẩn có sẵn**:

| User status | Ý nghĩa quản trị | Cam kết mua mới | Chi phí muộn hợp lệ | Quyết toán |
|---|---|---|---|---|
| ZCHO | Chờ phê duyệt triển khai | Chặn | Chặn theo thiết kế chờ duyệt | Chưa mở trong ca mẫu |
| ZMO | Được thực hiện | Cho phép nếu các kiểm soát khác đạt | Cho phép nếu các kiểm soát khác đạt | Theo quy tắc được cấu hình |
| ZKCM | Dừng cam kết mới, chuẩn bị đóng | Chặn | Chỉ cho loại nghiệp vụ được chỉ định | Giữ mở nếu system status cho phép |

Để triển khai ma trận, chọn đúng business transaction trong status profile và kiểm tra ảnh hưởng trên WBS. Đặt chữ “chờ duyệt” trong mô tả mà không gắn điều khiển nghiệp vụ chỉ tạo nhãn thông tin. Không dùng user status để lách một nghiệp vụ bị system status cấm.

### Những điểm phải kiểm chứng theo cấp

- WBS-10 có thể đã sang giai đoạn khác WBS-20; không chỉ đọc trạng thái project definition.
- Trước khi đổi trạng thái ở cha, kiểm tra phạm vi tác động lên các con và đối tượng liên quan.
- Giữ riêng cột “cho phép ghi chi phí” và “đủ căn cứ nghiệm thu/tính phí”.
- Khi chuyển sang trạng thái hoàn tất kỹ thuật, không kết luận mọi hạch toán đã bị khóa.
- Trước đóng kế toán, phải kiểm tra phát sinh muộn, cam kết còn mở và yêu cầu quyết toán của giải pháp thực tế.

Bản thân ngưỡng ngân sách không xác minh được khách đã ký biên bản. Nếu cần bảo đảm “WBS-20 chỉ được nghiệm thu sau WBS-10”, thiết kế thêm cổng phê duyệt có bằng chứng, workflow hoặc kiểm tra mở rộng phù hợp. Trong phòng học không có chức năng tương ứng, dùng danh sách kiểm soát và người phê duyệt trạng thái; ghi rõ đây là **mô phỏng kiểm soát thủ công**, không tuyên bố SAP tự hiểu quan hệ nghiệp vụ chỉ từ mã WBS.

## 8. Đề thực hành DV-07: ngân sách WBS-20

### Dữ kiện dùng trong bài

Dùng **bản sao** của PS-07 cho biến thể kiểm soát WBS, không cộng vào báo cáo dự án dịch vụ gốc. Hợp đồng HD-07 của KH-07 bằng VND, bỏ qua thuế. WBS-10 là tư vấn; WBS-20 là triển khai.

Trong dữ liệu gốc, WBS-20 có 8 giờ thực làm ngày 26/06/2026. Chi phí nội bộ 400.000 đồng/giờ; có thêm 400.000 đồng chi phí nội bộ tự chịu. Chỉ 5 giờ được duyệt ngay, 3 giờ bị trả về vì thiếu biên bản. Ngày 04/07 chỉ duyệt bổ sung đúng 3 giờ đó, không phát sinh giờ làm hay chi phí mới. Vì vậy chi phí WBS-20 dùng làm số ban đầu vẫn là **3,6 triệu**, không phải 2 triệu và cũng không tăng thêm 1,2 triệu khi duyệt lại.

Biến thể ngân sách cho WBS-20:

- Ngân sách 10 triệu.
- Thực chi ban đầu 3,6 triệu.
- Cam kết mở 4 triệu.
- Quy tắc mẫu: vượt 90% cảnh báo; vượt 100% chặn.
- Từ trạng thái ban đầu, nghiệm thu dịch vụ thuê ngoài 1,5 triệu trên cam kết 4 triệu.
- Sau đó đóng phần chưa thực hiện để giải phóng cam kết còn lại.
- Trong **bản sao tập hợp chi phí nội bộ** riêng, quy tắc mẫu chuyển 100% của 5,1 triệu về CC-20.

### Nhiệm vụ

1. Lưu phiếu thiết kế cấu hình và ảnh số ban đầu.
2. **Nhánh A:** thử đơn bổ sung 2 triệu từ trạng thái ban đầu. Tính mức dùng dự kiến và kiểm tra cảnh báo khi lưu.
3. **Nhánh B:** quay về một bản sao có đúng trạng thái ban đầu, thử đơn bổ sung 3 triệu. Chứng minh lỗi chặn và không có dòng cam kết mới.
4. **Nhánh C:** cũng bắt đầu lại từ trạng thái ban đầu, nghiệm thu 1,5 triệu trên đơn có cam kết 4 triệu; kiểm tra cập nhật thực tế/cam kết. Sau đó đóng phần chưa thực hiện.
5. Thử một đơn nhỏ khi user status chặn cam kết mới, rồi so với khi trạng thái mở. Giữ ngân sách và số ban đầu giống nhau để tách nguyên nhân.
6. Trước bước hoàn tất, kiểm tra 3 giờ bị trả đã xử lý đúng hồ sơ, không ghi thêm chi phí do duyệt lại.
7. Trong bản sao chi phí nội bộ riêng, kiểm tra receiver CC-20, quy tắc 100%, số dư trước/sau quyết toán.
8. Ghi kết luận: điều kiện nào được SAP kiểm soát, điều kiện nào đang mô phỏng thủ công?

**Không thực hiện A rồi cộng tiếp B hoặc C trên cùng số dư.** Nhánh A được lưu sẽ làm thay đổi cam kết; phải dùng bản sao hoặc trạng thái khởi tạo độc lập để tránh phép thử sau sai nền.

## 9. Tự đối chiếu kết quả

### 9.1. Hai ca ngưỡng phải độc lập

| Nhánh | Assigned trước thử | Cam kết tăng dự kiến | Assigned dự kiến | Tỷ lệ | Kết quả phải quan sát |
|---|---:|---:|---:|---:|---|
| A | 7,6 | 2,0 | 9,6 | 96% | Cảnh báo; nếu xác nhận và lưu thì có cam kết tăng đúng 2,0 |
| B | 7,6 | 3,0 | 10,6 | 106% | Lỗi chặn; sau thử assigned vẫn 7,6, cam kết vẫn 4,0 |

Đơn vị: triệu đồng. Kết luận ca B không chỉ dựa vào hộp thoại. Phải kiểm tra không có chứng từ/dòng mới được ghi và số sau thử không tăng. Nếu giao diện đã tạo bản nháp, phân biệt bản nháp với cam kết đã cập nhật.

### 9.2. Nghiệm thu là chuyển dạng sử dụng, không cộng hai lần

Trong nhánh C, giả định nghiệm thu dịch vụ đã được chấp nhận và có ghi nhận chi phí theo giải pháp mua dịch vụ được cấu hình. Một bản ghi tạm chưa được chấp nhận chưa đủ để kết luận đã có actual cost.

| Mốc của nhánh C | Chi phí phát sinh lũy kế | Cam kết mở | Assigned value | Khả dụng |
|---|---:|---:|---:|---:|
| Ban đầu | 3,6 | 4,0 | 7,6 | 2,4 |
| Sau nghiệm thu 1,5 | 5,1 | 2,5 | 7,6 | 2,4 |
| Sau đóng phần chưa thực hiện | 5,1 | 0 | 5,1 | 4,9 |

Không tính `5,1 + 4,0 = 9,1`: phép tính đó giữ lại phần cam kết 1,5 đã chuyển thành chi phí. Không ghi credit chi phí 2,5 chỉ vì không thực hiện nốt đơn; đó là giải phóng **cam kết**, không phải đảo một dịch vụ đã nhận.

Đối chiếu lịch sử đơn mua, chứng từ nghiệm thu, chứng từ ghi chi phí và báo cáo cam kết theo cùng dòng. Nếu đóng đơn mà cam kết chưa về 0, tìm nguyên nhân ở cập nhật cam kết và trạng thái dòng; không xóa số trong bảng báo cáo cho khớp đáp án.

### 9.3. Quyết toán không phải hoàn lại ngân sách đã tiêu

Bản sao tập hợp chi phí nội bộ có quy tắc mẫu 100% về CC-20:

```text
Chi phí phát sinh được tập hợp             5,1 triệu
Credit quyết toán trên đối tượng gửi       5,1 triệu
Số dư cần quyết toán sau xử lý             0,0 triệu
Khoản nhận trên CC-20 theo chứng từ         5,1 triệu
```

Phải kiểm tra settlement profile cho phép receiver, quy tắc đúng kỳ và đủ tỷ lệ, log thành công và chứng từ đối ứng. Đây là nhánh **chi phí nội bộ**, không phải chỉ thị chuyển toàn bộ chi phí/doanh thu của dự án khách hàng gốc về cost center.

Trong cơ chế PS cổ điển này, credit quyết toán về cost center không tự giảm assigned value. Báo cáo chi phí có thể khác giá trị dùng cho AVC; đối chiếu với thông tin trong chức năng ngân sách. [SAP Help: Availability Control Calculation in Projects](https://help.sap.com/docs/SUPPORT_CONTENT/prosys/3363505240.html).

Vì vậy tách rõ:

- **Số dư CO cần quyết toán:** đã về 0 trong nhánh mẫu.
- **Chi phí đã tiêu ngân sách:** vẫn có thể là 5,1.
- **Khả dụng sau giải phóng cam kết:** 4,9 trong phép thử này, không tự nhảy lên 10.

Nếu báo cáo sau quyết toán khác, kiểm tra nó đang hiển thị net actual hay assigned value, cùng các quy tắc cập nhật cụ thể. Không chỉnh ngưỡng hoặc nhập thêm ngân sách để che sự khác nhau giữa hai chỉ tiêu.

### 9.4. Giữ riêng công nợ khách hàng

Trong hồ sơ dịch vụ gốc, sau giảm giá ngày 12/07/2026, khoản chưa thu còn 1,5 triệu vẫn là phải thu. Hoàn tất kỹ thuật của WBS không chứng minh khoản đó đã được trả, bị xóa hoặc được bù trừ. Theo dõi công nợ FI độc lập; không dùng số dư quyết toán WBS bằng 0 làm bằng chứng khách đã thanh toán.

## 10. Bộ kiểm thử trạng thái và ngân sách kết hợp

| Ca thử | Điều kiện | Kết quả thiết kế | Bằng chứng tối thiểu |
|---|---|---|---|
| ST-01 | Ngân sách đủ, trạng thái chặn mua mới | Không ghi cam kết | Thông báo trạng thái và số cam kết không đổi |
| ST-02 | Trạng thái mở, mức dùng dự kiến 96% | Cảnh báo theo quy tắc mẫu | Cảnh báo, người xác nhận, dòng đã lưu nếu tiếp tục |
| ST-03 | Trạng thái mở, mức dùng dự kiến 106% | Chặn | Thông báo AVC, không có cam kết tăng |
| ST-04 | Đơn nhỏ trên WBS khác | Chỉ chịu kiểm soát đúng đối tượng đó | WBS hạch toán, controlling element và profile thực tế |
| ST-05 | WBS con không mang ngân sách, nếu có trong thiết kế | Kiểm soát theo controlling element được xác định | Báo cáo chỉ ra đối tượng ngân sách, không đoán theo tên |
| ST-06 | Đóng cam kết còn 2,5 | Cam kết về 0, không giảm chi phí đã phát sinh | Lịch sử đơn và báo cáo sau cập nhật |
| ST-07 | Quyết toán nhánh nội bộ 5,1 về CC-20 | Số dư gửi về 0, receiver nhận đủ | Rule, log, chứng từ, đối chiếu trước/sau |

Ca ST-04 và ST-05 chỉ thực hiện khi bản sao có đủ dữ liệu được phê duyệt. Không tự tạo số ngân sách hoặc giao dịch cho WBS-10 để hoàn thiện bảng.

Không dựa vào thứ tự xuất hiện thông báo để kết luận lớp khác đã đạt. Muốn chứng minh AVC chặn, giữ trạng thái mở. Muốn chứng minh trạng thái chặn, dùng số tiền nằm dưới ngưỡng AVC. Đây là cách cô lập biến kiểm thử.

## 11. Chẩn đoán sai lệch theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Không nên làm |
|---|---|---|
| 106% vẫn lưu được | AVC active chưa; controlling element; nhóm nghiệp vụ; cơ sở current/release; mức lỗi | Tự coi cảnh báo là lỗi chặn |
| 96% bị chặn | Thông báo là trạng thái hay ngân sách; release thực có thấp hơn 10 không | Tăng ngân sách ngay khi chưa biết nguyên nhân |
| Báo cáo khả dụng không ra 2,4 | Tiền tệ, đơn vị hiển thị, cam kết mở, phần miễn trừ, network/order, số liệu cập nhật | Chỉ lấy tổng giá trị PO rồi cộng toàn bộ actual |
| Chi phí nhận dịch vụ tăng nhưng cam kết giữ nguyên | Cùng dòng đơn chưa; trạng thái chấp nhận; cơ chế giảm cam kết | Đếm phần dịch vụ đã nhận hai lần |
| Đã đổi trạng thái cha nhưng WBS con vẫn sai | Trạng thái thực của từng đối tượng và phạm vi thay đổi | Giả định mọi cấp luôn đồng nhất |
| Quyết toán về 0 nhưng assigned vẫn 5,1 | Net actual khác assigned; receiver có được kiểm soát ngân sách không | Kết luận hệ thống giữ chi phí trùng |
| Giờ bị trả làm giảm chi phí thực tế | Chi phí dựa giờ thực làm hay giờ tính phí | Xóa chi phí của giờ thực làm chỉ vì chưa đủ hồ sơ |

Nếu dữ liệu AVC nghi không nhất quán sau thay đổi cấu hình, ghi bằng chứng và dùng quy trình chuẩn của hệ thống đào tạo để kiểm tra/cập nhật lại. Không tắt AVC như một cách làm chứng từ vượt kiểm soát được lưu thành công.

## 12. Hồ sơ nghiệm thu cấu hình

Một kết quả đạt phải có:

- Bản thiết kế được chốt: cấp ngân sách, tiền tệ, tổng thể/năm, current/release, phạm vi giá trị và nhóm nghiệp vụ.
- Bằng chứng gán profile thực tế và AVC active trên đối tượng kiểm soát.
- Ma trận trạng thái đã được chuyển thành điều khiển nghiệp vụ, không chỉ nhãn.
- Số ban đầu 3,6 thực chi, 4 cam kết, 7,6 assigned và 2,4 khả dụng.
- Hai nhánh độc lập chứng minh 96% cảnh báo và 106% chặn.
- Nhánh nghiệm thu chứng minh chuyển 1,5 từ cam kết sang thực chi, rồi giải phóng 2,5.
- Quyết toán nhánh nội bộ 5,1 về CC-20 với số dư cần quyết toán bằng 0.
- Ghi riêng những điều kiện thủ công: kiểm tra đủ hồ sơ giờ, nghiệm thu WBS-10 trước WBS-20 và theo dõi phải thu.
- Không đưa giao dịch bản sao kiểm thử vào doanh thu, chi phí hay lợi nhuận của dự án gốc.

**Kết luận:** ngân sách giới hạn quyền sử dụng nguồn lực; AVC phản ứng với giá trị của từng giao dịch; trạng thái điều khiển loại nghiệp vụ được phép. Thiết kế đúng phải nối được ba lớp ở đúng cấp WBS và chứng minh bằng chứng từ cùng số liệu trước/sau, thay vì chỉ chụp một màn hình báo “đã lưu”.
