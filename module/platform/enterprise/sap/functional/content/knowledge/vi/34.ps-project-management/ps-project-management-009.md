# Truy giờ công tính phí và chi phí còn phải thực hiện theo WBS khi khách lùi mốc nghiệm thu

## 1. Mục tiêu và phạm vi

Trong quản lý dự án SAP PS, khách lùi ngày ký nghiệm thu không làm các giờ đã thực hiện biến mất. Người phụ trách chức năng SAP cần truy được cùng một dòng công việc qua bảng giờ, đối tượng chịu chi phí, hồ sơ nghiệm thu, yêu cầu tính phí và chứng từ kế toán. Đồng thời, họ phải phân biệt công việc chưa làm với công việc đã làm nhưng đang chờ hồ sơ.

Sau bài này, người học có thể:

- Tách giờ thực làm, giờ được duyệt, giờ khách nghiệm thu và giờ đã lập hóa đơn theo WBS.
- Giải thích vì sao doanh thu, hóa đơn và chi phí có thể nằm ở các kỳ khác nhau.
- Đối chiếu chi phí thực tế với ước tính chi phí còn phải thực hiện, không lấy giờ chưa nghiệm thu làm giờ còn phải làm.
- Xử lý một lần duyệt bổ sung mà không tạo lại giờ hoặc nhân đôi chi phí.
- Lập danh sách ngoại lệ có người xử lý, căn cứ và điều kiện gỡ chặn.

Bài dùng tình huống **DV-07 · Dự án dịch vụ qua hai kỳ** trong phạm vi SAP Functional: liên kết dữ liệu dự án PS, kiểm soát chi phí CO, hóa đơn SD và công nợ FI. Các quy tắc doanh thu, đơn giá và thời điểm dưới đây là quy ước của bài tập, không phải chính sách kế toán áp dụng cho mọi doanh nghiệp.

**Phạm vi giải pháp minh họa:** SAP PS truyền thống có thể kết hợp bảng giờ CATS, chi phí CO và hóa đơn SD. Không mặc định chức năng hoặc ứng dụng của SAP S/4HANA Cloud Professional Services tương đương hoàn toàn với PS truyền thống. Tên màn hình, quyền, kỳ mở và cách chuyển bảng giờ phải được xác nhận theo phiên bản hệ thống đang học.

## 2. Năm câu hỏi phải trả lời riêng

Một dòng bảng giờ không có một trạng thái duy nhất cho mọi mục đích.

| Góc nhìn | Câu hỏi cần trả lời | Căn cứ chính | Không được suy ra ngay |
|---|---|---|---|
| Thực hiện | Nhân sự đã thực sự làm bao nhiêu giờ, vào ngày nào? | Dòng bảng giờ, nhật ký công việc | Khách đã đồng ý trả tiền |
| Phê duyệt nội bộ | Bao nhiêu giờ đã được người có thẩm quyền duyệt? | Lịch sử duyệt, lý do trả về | Đã nghiệm thu hoặc đã chuyển thành công sang CO/PS |
| Thương mại | Khách đã nghiệm thu dòng nào, số lượng nào? | Biên bản và phạm vi hợp đồng | Đã xuất hóa đơn |
| Tài chính | Chi phí, doanh thu và phải thu đã được ghi nhận ở kỳ nào? | Chứng từ và dòng hạch toán | Tiền đã về hoặc công việc đã kết thúc |
| Dự báo | Từ thời điểm chốt còn phải làm hoặc mua gì? | Ước lượng cập nhật, cam kết còn mở, xác nhận phạm vi | Bằng số giờ chưa nghiệm thu hay ngân sách còn lại |

Trong CATS, dữ liệu được chuyển đến ứng dụng đích theo quy trình phát hành và phê duyệt được thiết lập. Vì vậy, phải kiểm tra kết quả chuyển chứ không chỉ nhìn trạng thái duyệt. [SAP Learning: Activity Confirmation and CATS](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/executing-projects-using-activity-confirmation-and-the-cross-application-time-sheet-cats).

Ví dụ: một nhân sự đã làm 8 giờ, nội bộ duyệt 5 giờ, khách chưa nghiệm thu giờ nào. Các số **8, 5, 0** đồng thời đúng vì đo ba việc khác nhau. Nếu 3 giờ bị trả về chỉ vì thiếu biên bản, chúng chưa trở thành 3 giờ công việc tương lai.

### 2.1. Quy tắc tập hợp giờ trong bài

Đối với một dòng dịch vụ của DV-07:

```text
Giờ đủ điều kiện tính phí
  = Giờ thực làm thuộc phạm vi hợp đồng
    đồng thời được duyệt nội bộ
    đồng thời được khách nghiệm thu.

Giờ có thể đưa vào lần lập hóa đơn hiện tại
  = Giờ đủ điều kiện tính phí
    trừ phần đã lập hóa đơn hợp lệ trước đó.
```

Đây là phép chọn theo điều kiện và theo dòng, không phải cộng ba chỉ tiêu giờ. Một dòng có thể thuộc nhiều nhóm trạng thái; không cộng “giờ chờ duyệt” với “toàn bộ giờ chờ nghiệm thu” nếu chúng giao nhau.

Đơn giá bán 1.000.000 đồng/giờ dùng cho tính phí. Giá vốn nội bộ 400.000 đồng/giờ dùng cho chi phí. Không thay đơn giá bán bằng giá vốn và không áp dụng tỷ lệ giá bán/giá vốn cho mọi khoản chi hộ.

## 3. Dữ kiện thực hành cần dùng

### 3.1. Phạm vi và quy ước

- Hợp đồng **HD-07**, khách hàng **KH-07**, dự án **PS-07**, tiền tệ VND, bỏ qua thuế.
- **WBS-10:** tư vấn. **WBS-20:** triển khai; chỉ được nghiệm thu sau WBS-10.
- Báo giá **BG-07** dự kiến 20 giờ. Đề nghị thêm 2 giờ chưa được duyệt và chưa có trong bảng giờ.
- Chỉ giờ được duyệt và khách nghiệm thu mới được tính phí, đơn giá 1.000.000 đồng/giờ.
- Chi phí nội bộ 400.000 đồng cho mỗi giờ thực làm, kể cả giờ phải sửa hồ sơ. Chi phí ghi ở tháng phát sinh, không vốn hóa.
- Chi hộ được khách duyệt thu lại đúng giá. Doanh thu phát sinh khi nghiệm thu; hóa đơn có thể lập sau.
- Chốt tháng theo giờ Việt Nam. Tranh chấp thanh toán không tự động đảo nghiệm thu; chỉ giảm doanh thu khi hai bên ký giảm giá.

### 3.2. Dòng thời gian

| Ngày năm 2026 | Chứng từ | Nội dung |
|---|---|---|
| 25/06 | TS-10 | 12 giờ WBS-10, được duyệt đủ |
| 26/06 | TS-20 | 8 giờ WBS-20, duyệt 5 giờ; trả về 3 giờ vì thiếu biên bản |
| 28/06 | EX-07 | Chi hộ WBS-10 là 600.000 được thu lại; chi phí nội bộ WBS-20 là 400.000 tự chịu |
| 30/06 | AC-06 | Nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ; hoãn toàn bộ WBS-20 |
| 02/07 | INV-10 | Lập hóa đơn cho AC-06 |
| 04/07 | TS-20R | Duyệt bổ sung đúng 3 giờ của TS-20; không khai thêm giờ hoặc chi phí |
| 05/07 | AC-07, INV-20 | Nghiệm thu và lập hóa đơn 8 giờ WBS-20 |
| 08/07 | PAY-07 | Thu 18.600.000: hết INV-10 và 6.000.000 của INV-20 |
| 12/07 | CM-07 | Hai bên duyệt giảm 500.000 cho INV-20; phần còn lại chưa trả vẫn là phải thu |

Trong bản sao lập kế hoạch, NV-07 chỉ có 8 giờ trống ngày 26/06 nhưng được xếp 8 giờ cho PS-07 và 3 giờ cho PS-08. Phải đổi lịch hoặc đổi người cho 3 giờ trùng trước khi chốt kế hoạch. Không sửa ngược giờ thực tế của PS-07 để làm kế hoạch trông hợp lệ.

## 4. Tổ chức dữ liệu để truy đến từng dòng

### 4.1. Khóa và liên kết tối thiểu

Một bảng điều tra cần chứa ít nhất:

| Nhóm | Trường cần giữ |
|---|---|
| Định danh | Dự án, WBS, mã dòng nguồn, chứng từ/dòng, tham chiếu bản điều chỉnh |
| Thời gian | Ngày thực hiện, kỳ hạch toán, thời điểm duyệt, ngày nghiệm thu, thời điểm chốt báo cáo |
| Khối lượng | Giờ thực làm, giờ được duyệt, giờ được nghiệm thu, giờ đã lập hóa đơn |
| Chi phí | Loại chi phí, số lượng, đơn giá vốn, số tiền, chứng từ CO/FI hoặc khoản mô phỏng |
| Thương mại | Hợp đồng/dòng, đơn giá bán, lý do chờ tính phí, biên bản nghiệm thu |
| Hóa đơn | Chứng từ/dòng hóa đơn, chứng từ giảm giá, số tiền còn mở |
| Dự báo | Công việc còn lại, giờ dự kiến còn lại, chi phí còn lại, ngày dự kiến, người xác nhận |

Khóa dòng bảng giờ phải giữ được qua lần sửa. Khi TS-20R duyệt bổ sung 3 giờ, liên kết trở về 3 giờ gốc của TS-20. TS-20R là bằng chứng thay đổi phê duyệt, không phải một bảng giờ mới chứa thêm 3 giờ.

Giữ **ngày thực hiện** và **ngày duyệt** ở hai cột khác nhau. Báo cáo nhìn tại 30/06 chỉ được dùng trạng thái đã biết tại thời điểm chốt; báo cáo nhìn tại 04/07 có thể thấy kết quả duyệt bổ sung. Không âm thầm thay lịch sử tháng 6 thành “đã duyệt 20 giờ tại 30/06”.

### 4.2. Đối tượng chi phí không chỉ là nhãn WBS

Khi chi phí được ghi ở network activity rồi tổng hợp lên WBS, phải truy được đối tượng gốc và quan hệ gán WBS. Không cộng cả tổng WBS với các dòng activity bên dưới, vì có thể đếm cùng chi phí hai lần.

Có thể dùng **Project Cost Overview** để phân tích chi phí thực tế và kế hoạch theo cấu trúc dự án; khi đối chiếu phải xuống dòng chi phí của đối tượng liên quan. Khả năng ứng dụng tùy phiên bản. [SAP Help: Project Cost Overview](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/1448cfa991784030b1a4a39f425cfd1c.html).

Nếu hệ thống học không có liên kết hồ sơ khách nghiệm thu, dùng sổ dịch vụ mô phỏng có khóa dòng, đường dẫn chứng cứ, người xác nhận và lịch sử thay đổi. Ghi rõ đây là lớp đối chiếu ngoài hệ thống, không gọi nó là trạng thái chuẩn sẵn có của WBS.

## 5. Cách xử lý khi khách lùi mốc

### Bước 1. Chụp số liệu tại thời điểm chốt

Trên dữ liệu mẫu hoặc bản sao, cố định phạm vi PS-07, hai WBS, VND, năm 2026 và thời điểm chốt 18:00 ngày 30/06 theo giờ Việt Nam. Lưu riêng:

1. Dòng bảng giờ và lịch sử duyệt.
2. Dòng chi phí đã hạch toán cùng dòng thực làm chưa chuyển thành công.
3. Hồ sơ nghiệm thu AC-06.
4. Danh sách nguồn tính phí, hóa đơn và chứng từ doanh thu.
5. Phiên bản kế hoạch gốc và ước tính cập nhật.

Không so một báo cáo bảng giờ chạy sau 04/07 với một báo cáo chi phí chốt 30/06 rồi kết luận dữ liệu tháng 6 đã sai chỉ vì trạng thái duyệt khác nhau.

### Bước 2. Phân loại ngoại lệ thay vì chuyển hết sang tháng sau

Tại 30/06, lập các nhóm xử lý:

| Dòng/nhóm | Trạng thái | Việc cần làm | Điều không được làm |
|---|---|---|---|
| TS-10: 12 giờ | Đã duyệt, đã nghiệm thu | Ghi nhận theo AC-06; theo dõi chờ hóa đơn | Chờ INV-10 mới ghi thêm doanh thu tháng 7 |
| TS-20: 5 giờ | Đã duyệt, chưa nghiệm thu | Theo dõi chờ AC-07 | Cho qua chỉ vì đã được nội bộ duyệt |
| TS-20: 3 giờ | Đã thực làm, bị trả về, chưa nghiệm thu | Bổ sung biên bản, duyệt lại đúng dòng | Xóa giờ thực làm hoặc nhập lại thành giờ tháng 7 |
| EX-07/WBS-10: 600.000 | Chi hộ được duyệt và nghiệm thu | Thu lại đúng giá, theo dõi riêng với tiền công | Tính thành 0,6 giờ hoặc áp đơn giá công |
| EX-07/WBS-20: 400.000 | Chi phí tự chịu | Giữ trong chi phí WBS-20 | Tự động chuyển thành khoản thu khách |
| Đề nghị thêm 2 giờ | Chưa duyệt, chưa nằm trong bảng giờ | Giữ trong danh sách thay đổi phạm vi | Cộng vào 20 giờ thực làm hay giờ đủ điều kiện tính phí |

Ba giờ bị trả về nằm trong toàn bộ 8 giờ chưa nghiệm thu của WBS-20. Nếu muốn chia nhóm không trùng, dùng **5 giờ chờ nghiệm thu** và **3 giờ chờ bổ sung hồ sơ rồi nghiệm thu**, tổng bằng 8 giờ.

### Bước 3. Xử lý chi phí thiếu do bảng giờ chưa chuyển

Quy ước bài tập yêu cầu ghi chi phí của **20 giờ đã làm trong tháng 6**. Trong một cấu hình chỉ chuyển giờ sau duyệt, không thể mặc định toàn bộ 8 giờ TS-20 đã tạo chứng từ chi phí.

Cách kiểm tra:

- Đối chiếu 12 giờ TS-10 và 8 giờ TS-20 với lượng giờ đã thực sự ghi ở đối tượng chi phí.
- Kiểm tra trạng thái chuyển, nhật ký lỗi và chứng từ phát sinh; trạng thái “được duyệt” chưa thay cho chứng từ thành công.
- Nếu 3 giờ bị trả về chưa vào chi phí, phần cần giải thích là **3 × 400.000 = 1.200.000 đồng**.
- Trên sổ mô phỏng, lập dòng điều chỉnh chi phí tháng 6 có tham chiếu 3 giờ gốc và cờ theo dõi chuyển bảng giờ sau này. Nếu hệ thống thật cần bút toán dồn tích, dùng quy trình kế toán được phê duyệt, không giả phê duyệt bảng giờ để vượt quy trình.
- Khi duyệt bổ sung ngày 04/07, đối chiếu phần tự động phát sinh với dòng điều chỉnh đã có. Bù trừ hoặc đảo phần tạm ghi theo thiết kế đã chọn để không tăng chi phí dự án lần thứ hai.

Có hai đường chứng minh chi phí: chứng từ đã ghi thực tế và điều chỉnh được kiểm soát cho phần chưa ghi. Hai đường phải loại trừ trùng nhau. Bài này không quy định số tài khoản hay loại chứng từ bắt buộc cho mọi SAP system.

### Bước 4. Giữ chặn tính phí cho phần chưa nghiệm thu

Trong resource-related billing, DIP sử dụng dữ liệu nguồn thực tế và có bước xử lý khoản đưa vào yêu cầu tính phí. Sự tồn tại của chi phí nguồn không đồng nghĩa mọi khoản đều phải thu khách. [SAP Learning: Performing Resource-Related Billing](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/performing-resource-related-billing).

Áp dụng riêng cho HD-07:

- Chỉ chọn phần đã có đủ phê duyệt nội bộ và nghiệm thu.
- Tại 30/06, chọn 12 giờ WBS-10 và chi hộ 600.000; loại WBS-20 khỏi danh sách được phép lập hóa đơn.
- Ngày 04/07, việc duyệt bổ sung không tự mở quyền tính phí: vẫn chờ AC-07.
- Ngày 05/07, sau AC-07, mới đủ điều kiện tính phí 8 giờ WBS-20.
- Kiểm tra số lượng và giá bán; không lấy tổng chi phí WBS-20 là 3.600.000 làm doanh thu bán 8 giờ.

Nếu dùng chặn hóa đơn trong SD, ghi rõ chặn ở chứng từ hoặc dòng nào, lý do và ai được phép gỡ. Không mặc định chỉ đổi trạng thái WBS là sẽ chặn được mọi đường lập hóa đơn. Trong môi trường thiếu chức năng, mô phỏng danh sách được phép tính phí có kiểm tra hai điều kiện và tham chiếu nghiệm thu.

### Bước 5. Cập nhật lịch và dự báo, không dời chi phí đã phát sinh

Tách ba loại ngày:

1. **Ngày thực hiện:** TS-10 ngày 25/06, TS-20 ngày 26/06.
2. **Ngày dự kiến hoặc thực tế nghiệm thu:** thay đổi theo trao đổi khách hàng; AC-07 thực tế là 05/07.
3. **Ngày dự kiến hoặc thực tế hóa đơn:** INV-10 là 02/07, INV-20 là 05/07.

Giữ kế hoạch gốc BG-07 để đo lệch. Lưu dự báo mới có thời điểm, người cập nhật và lý do hoãn. Điều kiện WBS-20 chỉ nghiệm thu sau WBS-10 phải được kiểm tra bằng hồ sơ; một quan hệ lịch kỹ thuật không thay được chữ ký nghiệm thu.

Trong bản sao nguồn lực, mức xếp lịch của NV-07 là 11/8 giờ, tương đương **137,5%**, vượt 3 giờ. Ghi phương án đổi lịch hoặc đổi người cho 3 giờ, rồi kiểm tra lại tổng tải. Đây là sửa kế hoạch, không sửa số giờ đã làm.

## 6. Chi phí còn phải thực hiện: dự báo gì và không dự báo gì?

### 6.1. Ba đại lượng dễ nhầm

- **Chi phí thực tế:** chi phí của công việc và khoản chi đã phát sinh.
- **Cam kết còn mở:** nghĩa vụ mua sắm chưa chuyển hết thành thực chi hoặc chưa được đóng theo quy trình.
- **ETC, ước tính chi phí còn phải thực hiện:** phần chi phí dự kiến còn phát sinh từ thời điểm chốt đến lúc hoàn thành phạm vi còn lại.

Ngân sách còn khả dụng trả lời khả năng sử dụng hạn mức, không tự trả lời công việc còn tốn bao nhiêu. “Remaining Plan” trong một báo cáo cũng không nên tự đổi tên thành ETC nếu chưa xác nhận cách tính, phiên bản và phạm vi.

PS có báo cáo phân biệt kế hoạch, thực tế, cam kết, kế hoạch còn lại và dự báo. Chọn đúng nhóm giá trị thay vì so các tổng khác bản chất. [SAP Help: Cost Reports](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/69c3a05bb8d44f02bdd2abe5e822da8e/3506b753128eb44ce10000000a174cb4.html).

### 6.2. Bảng dự báo quản trị theo WBS

Với sổ dự báo của bài, quy ước **ETC tổng đã bao gồm phần cam kết dự kiến còn thực hiện**:

```text
ETC tổng =
    Giờ thực sự còn phải làm × giá vốn dự kiến
  + Phần mua ngoài còn dự kiến phải nhận và chịu chi phí
  + Các chi phí tương lai khác đã ước lượng, không trùng.

EAC = Chi phí thực tế lũy kế + ETC tổng.
```

Không cộng thêm toàn bộ cam kết một lần nữa vào EAC nếu đã tính chúng trong ETC tổng. Khi đọc một báo cáo SAP, kiểm tra định nghĩa các cột trước khi áp công thức của sổ quản trị này.

Dùng một bảng như sau:

| WBS | Thực tế đã đối chiếu | Công việc thực sự còn lại | Cam kết dự kiến tiếp tục thực hiện | ETC tổng | Người xác nhận/ngày |
|---|---:|---|---:|---:|---|
| WBS-10 | Chi phí lũy kế đến ngày chốt | Mô tả phần chưa hoàn tất, nếu có | Theo dòng mua sắm còn mở | Theo ước lượng được duyệt | Phụ trách WBS |
| WBS-20 | Chi phí lũy kế đến ngày chốt | Tách việc mới khỏi bổ sung bằng chứng cho giờ cũ | Theo dòng mua sắm còn mở | Theo ước lượng được duyệt | Phụ trách WBS |

**Điểm quyết định của DV-07:** 8 giờ WBS-20 đã được làm. Khách hoãn nghiệm thu cả 8 giờ không tạo ra ETC lao động bằng 8 × 400.000 = 3.200.000. Ba giờ cần duyệt lại cũng không tự tạo ETC bằng 1.200.000.

Lịch giao dịch xác nhận TS-20R không khai thêm giờ hoặc chi phí và kết quả tháng 7 của bài không có chi phí mới. Tuy nhiên, khi dự báo tại 30/06, không được dùng điều đã biết sau này làm bằng chứng rằng lúc đó chắc chắn không còn việc phải làm. Phải hỏi rõ: còn sửa sản phẩm, bàn giao, đi lại hoặc mua dịch vụ nào không? Nếu còn thiếu ước lượng, ghi **“chưa xác nhận”**, không điền 0.

Chỉ có thể chốt ETC bằng 0 sau khi người chịu trách nhiệm xác nhận không còn công việc gây chi phí, không còn mua ngoài dự kiến thực hiện và hồ sơ bổ sung không phát sinh giờ mới trong mô hình này. Đề nghị thêm 2 giờ chưa duyệt được giữ riêng thành rủi ro/thay đổi phạm vi; không biến nó thành giờ thực làm hoặc ETC cơ sở đã được phê duyệt.

### 6.3. Lưu ý khi dùng chức năng cost forecast của PS

Cost forecast chuẩn lưu ở phiên bản kế hoạch riêng, dựa trên phần việc còn lại của network activities; không tự lấy mọi kế hoạch trực tiếp trên WBS để tính. SAP cũng lưu ý giới hạn của simulation version. Vì vậy, bài thực hành chỉ có WBS và sổ giờ có thể dùng bảng ETC thủ công, ghi rõ là mô phỏng. Không tuyên bố đã chạy dự báo chuẩn. [SAP Learning: Creating a Cost Forecast](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/creating-a-cost-forecast).

Khi có network phù hợp, xác nhận dữ liệu, ngày chốt, cấu hình định giá và phiên bản dự báo với người quản trị trước khi thử trên bản sao được phép. Không dùng trạng thái hoàn thành kỹ thuật để làm đẹp dự báo trong khi còn việc phải thực hiện.

### 6.4. Đối chứng độc lập: cam kết chuyển sang thực chi

Dùng **bản sao kiểm soát ngân sách WBS-20**, không cộng số của bản sao này vào chi phí 9 triệu của dự án chính:

- Ngân sách 10 triệu.
- Ban đầu thực chi 3,6 triệu, cam kết mở 4 triệu.
- Nghiệm thu dịch vụ thuê ngoài 1,5 triệu trên cam kết hiện có.
- Sau đó đóng phần chưa thực hiện và giải phóng cam kết còn lại.

Theo quy tắc đơn giản của biến thể:

| Trạng thái | Thực chi | Cam kết mở | Thực chi + cam kết | Khả dụng theo ngân sách 10 |
|---|---:|---:|---:|---:|
| Ban đầu | 3,6 | 4,0 | 7,6 | 2,4 |
| Sau nghiệm thu 1,5 | 5,1 | 2,5 | 7,6 | 2,4 |
| Sau đóng phần còn lại | 5,1 | 0 | 5,1 | 4,9 |

Đơn vị: triệu đồng. Không cộng 1,5 vào thực chi mà giữ nguyên cam kết 4,0. Không gọi 4,9 còn khả dụng là ETC. Nếu đơn mua đã đóng nhưng phạm vi dự án còn cần mua thay thế, vẫn phải ước lượng chi phí tương lai đó.

## 7. Bài thực hành

Dùng dữ kiện mục 3 và chưa xem phần tự đối chiếu ở mục 8.

### Yêu cầu A. Bảng trạng thái tại 30/06

Theo từng WBS, lập các cột:

- Giờ thực làm, giờ được duyệt tại thời điểm chốt, giờ đủ điều kiện tính phí.
- Giờ đã lập hóa đơn, doanh thu đã nghiệm thu chưa lập hóa đơn.
- Chi phí giờ công, khoản chi khác và tổng chi phí.
- Ngoại lệ, người xử lý, bằng chứng cần bổ sung.

Giải thích vì sao bảng giờ có 17 giờ được duyệt nhưng chỉ 12 giờ đủ điều kiện tính phí.

### Yêu cầu B. Đi theo một dòng qua hai kỳ

Chọn 3 giờ bị trả về của TS-20. Ghi chuỗi liên kết từ dòng gốc đến TS-20R, AC-07 và INV-20. Chứng minh:

1. Ngày 04/07 không tạo thêm 3 giờ thực làm.
2. Tổng giờ dự án vẫn là 20, không phải 23.
3. Chi phí của 3 giờ chỉ được ghi một lần và thuộc tháng 6 theo quy ước bài.
4. Duyệt bổ sung không thay thế nghiệm thu ngày 05/07.

### Yêu cầu C. Tách thay đổi lịch khỏi thay đổi ETC

Lập danh sách thông tin phải xác nhận để chốt ETC WBS-20 tại 30/06. Trả lời vì sao không thể dùng ngay các số sau làm ETC:

- 8 giờ chưa nghiệm thu.
- 3 giờ chưa được duyệt.
- 2 giờ được đề nghị thêm.
- Ngân sách còn khả dụng của một bản sao khác.

Nêu cách lưu kế hoạch gốc, dự báo lịch mới và người phê duyệt thay đổi. Sửa xung đột 3 giờ của NV-07 trong bản sao lập kế hoạch.

### Yêu cầu D. Bảng tài chính theo kỳ

Đối chiếu tháng 6, tháng 7 và toàn dự án theo các cột doanh thu, hóa đơn thuần, thu tiền, chi phí, lãi gộp, phải thu cuối kỳ và khoản đã nghiệm thu chưa lập hóa đơn. Với INV-10, chỉ rõ vì sao không được cộng thêm doanh thu tháng 7.

## 8. Tự đối chiếu

### 8.1. Giờ và chi phí tháng 6

| Chỉ tiêu tại 30/06 | WBS-10 | WBS-20 | PS-07 |
|---|---:|---:|---:|
| Giờ thực làm | 12 | 8 | 20 |
| Giờ được duyệt tại thời điểm chốt | 12 | 5 | 17 |
| Giờ đủ điều kiện tính phí | 12 | 0 | 12 |
| Giờ đã lập hóa đơn | 0 | 0 | 0 |
| Chi phí giờ công, triệu đồng | 4,8 | 3,2 | 8,0 |
| Chi phí khác, triệu đồng | 0,6 | 0,4 | 1,0 |
| Tổng chi phí, triệu đồng | 5,4 | 3,6 | 9,0 |
| Doanh thu, triệu đồng | 12,6 | 0 | 12,6 |
| Đã nghiệm thu chưa lập hóa đơn, triệu đồng | 12,6 | 0 | 12,6 |

Trong 12,6 triệu doanh thu WBS-10 có 12 triệu tiền công và 0,6 triệu chi hộ. Số 0,6 triệu không làm tăng số giờ. WBS-20 phát sinh đủ chi phí 3,6 triệu trong tháng 6 mặc dù chưa có doanh thu.

Ngày 04/07, số giờ đã duyệt lũy kế tăng từ 17 lên 20. Tổng giờ thực làm vẫn là 20. Đến AC-07 ngày 05/07, 8 giờ WBS-20 mới đủ điều kiện tính phí.

### 8.2. Doanh thu, hóa đơn và công nợ

Đơn vị: triệu đồng. Các cột hóa đơn thuần và doanh thu đã phản ánh CM-07 trong đúng tháng 7.

| Kỳ | Doanh thu | Hóa đơn thuần | Thu tiền | Chi phí | Lãi gộp | Phải thu cuối kỳ | Đã nghiệm thu chưa lập hóa đơn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tháng 6 | 12,6 | 0 | 0 | 9,0 | 3,6 | 0 | 12,6 |
| Tháng 7 | 7,5 | 20,1 | 18,6 | 0 | 7,5 | 1,5 | 0 |
| Cả dự án | 20,1 | 20,1 | 18,6 | 9,0 | 11,1 | 1,5 | 0 |

Dòng diễn giải tối thiểu:

- **30/06:** AC-06 làm phát sinh doanh thu 12,6 và khoản đã nghiệm thu chưa lập hóa đơn 12,6 theo quy ước.
- **02/07:** INV-10 chuyển 12,6 từ khoản chưa lập hóa đơn sang phải thu; không tạo doanh thu mới 12,6.
- **05/07:** AC-07/INV-20 làm phát sinh 8 triệu doanh thu và hóa đơn WBS-20.
- **08/07:** thu 18,6, gồm 12,6 của INV-10 và 6,0 của INV-20; phải thu còn 2,0.
- **12/07:** CM-07 giảm 0,5 doanh thu, hóa đơn thuần và công nợ; còn phải thu 1,5.

Nếu hệ thống thử tự động ghi doanh thu tại hóa đơn, phải mô phỏng hoặc cấu hình cơ chế chuyển khoản/điều chỉnh để tổng doanh thu vẫn chỉ ghi một lần theo nghiệm thu. Ghi rõ phương pháp đã dùng; không chỉ nhập đủ số báo cáo mà bỏ qua tác động bút toán.

Đối chiếu toàn dự án theo WBS:

| WBS | Doanh thu sau giảm giá | Chi phí | Lãi gộp |
|---|---:|---:|---:|
| WBS-10 | 12,6 | 5,4 | 7,2 |
| WBS-20 | 7,5 | 3,6 | 3,9 |
| Tổng | 20,1 | 9,0 | 11,1 |

Lãi gộp WBS-20 là kết quả cuối cùng của cả hai kỳ. Riêng tháng 6, WBS-20 đang có chi phí 3,6 và chưa có doanh thu. Không vì vậy mà tự chuyển chi phí sang tháng 7. Không cộng số dư phải thu cuối tháng 6 với cuối tháng 7 để tạo “phải thu cả dự án”.

### 8.3. Kết luận về ETC

Kết luận đạt phải có cả hai ý:

1. **Không còn 8 giờ phải làm chỉ vì 8 giờ chưa được nghiệm thu.** Chúng đã thực hiện ngày 26/06.
2. **Chưa thể khẳng định mọi chi phí tương lai bằng 0 chỉ bằng bảng giờ.** Cần xác nhận công việc còn lại và nghĩa vụ mua sắm tại thời điểm dự báo.

Sổ lịch sử của đề kết thúc với chi phí 9 triệu, tháng 7 không có chi phí mới. Nếu người học dựng dự báo 30/06 bằng thông tin có sẵn lúc đó, phải tách nhận định tại thời điểm chốt khỏi kết quả đã biết sau ngày 12/07.

## 9. Kiểm soát trước khi phát hành báo cáo

- [ ] Các dòng nguồn đều có dự án, WBS, chứng từ/dòng và ngày thực hiện.
- [ ] Đã giữ riêng số liệu thực làm, duyệt nội bộ, nghiệm thu và hóa đơn.
- [ ] 3 giờ TS-20R nối đúng dòng TS-20, không tăng giờ dự án lên 23.
- [ ] Chi phí 20 giờ và hai khoản EX-07 được ghi đủ một lần trong tháng 6.
- [ ] Có cách giải thích và xử lý phần giờ chưa chuyển thành chi phí.
- [ ] WBS-20 chưa được tính phí trước AC-07; quan hệ nghiệm thu sau WBS-10 được kiểm tra.
- [ ] INV-10 không tạo thêm 12,6 triệu doanh thu tháng 7.
- [ ] Tranh chấp chưa trả không tự đảo nghiệm thu; CM-07 mới giảm 0,5 triệu.
- [ ] ETC dựa trên công việc còn lại, không dựa trực tiếp vào giờ chưa nghiệm thu.
- [ ] Cam kết không bị cộng hai lần trong dự báo; số bản sao ngân sách không trộn vào dự án chính.
- [ ] 3 giờ trùng nguồn lực được xử lý ở kế hoạch; giờ thực tế không bị sửa để che lệch.
- [ ] Mọi phần mô phỏng được ghi rõ, có thời điểm chốt và người chịu trách nhiệm xác nhận.

**Điểm cần nhớ:** lùi nghiệm thu là thay đổi trạng thái thương mại và lịch dự kiến. Nó không tự thay đổi giờ đã làm, kỳ chi phí đã phát sinh hay lượng công việc thật sự còn phải hoàn thành.

