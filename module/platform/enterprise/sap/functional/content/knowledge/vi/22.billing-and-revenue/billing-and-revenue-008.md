# Phân biệt thời điểm lập hóa đơn với ghi nhận doanh thu theo hợp đồng và giải pháp áp dụng

## 1. Mục tiêu và phạm vi

Thời điểm lập hóa đơn trả lời khi nào doanh nghiệp tạo chứng từ yêu cầu khách thanh toán. Thời điểm ghi nhận doanh thu trả lời giá trị nào được ghi vào kết quả kinh doanh của kỳ theo hợp đồng, phương pháp kế toán và giải pháp đã được xác định. Hai thời điểm có thể trùng nhau, nhưng không được mặc định luôn trùng.

Trong chương **Billing và doanh thu** của SAP Functional, bài này hướng dẫn phân biệt sự kiện nghiệp vụ, chứng từ billing, bút toán doanh thu, khoản chưa lập hóa đơn, phải thu và thu tiền. Người học sẽ dùng dữ kiện **DV-07 · Dự án dịch vụ qua hai kỳ**, mã ngữ cảnh **du-an-dich-vu**, để kiểm tra một quy tắc cụ thể: doanh thu phát sinh khi khách nghiệm thu, hóa đơn lập sau đó, chi phí ghi ở tháng phát sinh và không vốn hóa.

Sau bài học, người học có thể:

- Đọc điều kiện hợp đồng trước khi chọn nguồn sự kiện ghi nhận.
- Phân biệt giờ thực làm, giờ được duyệt và giờ được khách nghiệm thu.
- Tính doanh thu, hóa đơn thuần, chi phí, lãi gộp, phải thu và khoản đã nghiệm thu chưa lập hóa đơn theo kỳ.
- Giải thích vì sao INV-10 tháng 7 không tạo lại doanh thu đã ghi tháng 6.
- Chọn hướng triển khai hoặc mô phỏng phù hợp với chức năng SAP thực có.
- Kiểm tra sự kiện fulfillment/recognition và invoice bằng các khóa riêng.
- Phân biệt chênh lệch kỳ hợp lệ với thiếu dữ liệu tích hợp.
- Xử lý giảm giá đã được chấp thuận mà không tự đảo nghiệm thu vì tranh chấp.

Quy tắc của DV-07 là quy ước minh họa để thử báo cáo, không phải chính sách kế toán bắt buộc cho mọi hợp đồng. Bài không đánh giá chuẩn mực hoặc quy định thuế của một quốc gia. Mọi phép tính chính đều bằng VND, **bỏ qua thuế** đúng dữ kiện. Các bút toán là mô hình đào tạo có nêu phương pháp, không khẳng định một ứng dụng SAP bất kỳ tự tạo đúng chúng khi chưa cấu hình và kiểm thử.

## 2. Sáu khái niệm phải tách trước khi tính

| Khái niệm | Câu hỏi được trả lời | Bằng chứng của DV-07 |
| --- | --- | --- |
| Thực hiện dịch vụ | Đã thực làm bao nhiêu? | TS-10 và TS-20 |
| Duyệt nội bộ | Giờ nào đáp ứng bước duyệt? | TS-10, phần được duyệt của TS-20, TS-20R |
| Khách nghiệm thu | Phần nào đạt điều kiện doanh thu của ca? | AC-06 và AC-07 |
| Lập hóa đơn | Đã yêu cầu khách thanh toán bao nhiêu? | INV-10, INV-20 và CM-07 khi tính thuần |
| Phải thu | Nghĩa vụ thanh toán còn ghi nhận bao nhiêu? | Hóa đơn, khoản giảm và phân bổ PAY-07 |
| Thu tiền | Tiền nào đã được nhận và dùng cho nghĩa vụ nào? | PAY-07 |

Trong một hợp đồng khác, sự kiện phù hợp để ghi nhận có thể khác. Đối với DV-07, đề bài đã chốt nghiệm thu của khách là điều kiện. Không thay điều kiện này bằng “đã làm”, “đã duyệt”, “đã lập billing” hoặc “khách đã trả”.

### 2.1. Lập billing, post kế toán và ghi nhận doanh thu

Có số billing document chứng minh bước lưu chứng từ Sales, chưa tự chứng minh journal entry đã được post. Khi billing được post sang Financial Accounting, tài khoản nhận giá trị còn phụ thuộc thiết kế kế toán và cơ chế recognition liên quan.

SAP mô tả billing data có thể chuyển tự động hoặc thủ công sang FI; successful posting tạo journal entry và cập nhật posting status. [SAP Help — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html)

Dù billing đã post, vẫn phải hỏi: phần net này đã là doanh thu mới của kỳ, đang xử lý khoản đã ghi nhận trước đó hay thuộc cơ chế deferral/recognition riêng? Trong DV-07, INV-10 là sự kiện lập phải thu cho doanh thu đã có từ AC-06.

### 2.2. Khoản chưa lập hóa đơn và phải thu không cùng một số dư

Bài dùng tên **đã nghiệm thu chưa lập hóa đơn** để giữ đúng định nghĩa dữ liệu của ca. Đây là khoản doanh thu đã ghi theo nghiệm thu nhưng chưa được chuyển thành nghĩa vụ hóa đơn trong mô hình báo cáo.

Tên tài khoản và phân loại tài chính thực tế của khoản này phải theo chính sách và thiết kế. Không mặc định mọi khoản “unbilled” trong mọi SAP report có cùng ý nghĩa pháp lý hoặc kế toán. Khi đọc ứng dụng có nhãn accrued revenue, unbilled receivable hoặc contract asset, cần đối chiếu định nghĩa với quy tắc của dự án.

Trong ca, tháng 6 có 12,6 triệu khoản này nhưng phải thu bằng 0. Hai số không mâu thuẫn: chưa có hóa đơn nào trong tháng 6.

### 2.3. Tranh chấp và giảm giá là hai sự kiện

Khách chưa trả do tranh chấp không tự đảo AC-07 hoặc xóa doanh thu. DV-07 chỉ điều chỉnh doanh thu khi hai bên ký giảm giá. Vì vậy:

- Trước CM-07: phần chưa trả vẫn là phải thu, doanh thu của 8 giờ đã nghiệm thu vẫn theo giá ban đầu.
- Ngày 12/07: CM-07 được chấp thuận giảm 500.000 VND, điều chỉnh doanh thu và số phải thu theo quy tắc ca.
- Sau CM-07: khoản chưa trả còn lại vẫn là phải thu, không tự ghi giảm thêm.

Không suy khoản giảm 500.000 là số giờ bị từ chối nghiệm thu. Ca đã nghiệm thu đủ 8 giờ WBS-20 và nêu giảm giá trị, không nêu đảo số giờ.

## 3. Đọc hợp đồng và chứng cứ trước khi chọn giải pháp

### 3.1. Ma trận câu hỏi hợp đồng

| Nội dung phải xác định | Quy tắc của DV-07 | Ảnh hưởng thiết kế |
| --- | --- | --- |
| Đối tượng và khách | HD-07, KH-07, PS-07 | Khóa liên hệ từ hợp đồng đến báo cáo |
| Phạm vi thực hiện | WBS-10 tư vấn, WBS-20 triển khai | Theo dõi riêng chi phí và kết quả |
| Điều kiện tính phí | Giờ được duyệt và khách nghiệm thu | Duyệt nội bộ chưa đủ |
| Giá bán | 1.000.000 VND/giờ | Tính giá trị phần được nghiệm thu |
| Chi hộ | Thu lại đúng giá khi khách duyệt | Tách chi hộ được thu với chi phí tự chịu |
| Điều kiện doanh thu | Khách nghiệm thu | AC là sự kiện cơ sở của ca |
| Billing | Sau nghiệm thu theo lịch | Cần xử lý doanh thu trước invoice |
| Chi phí | Theo tháng phát sinh, không vốn hóa | Không chuyển chi phí tháng 6 sang tháng 7 để làm đẹp margin |
| Điều chỉnh giá | Hai bên ký giảm giá | CM-07 là căn cứ giảm tháng 7 |
| Thu tiền | Theo PAY-07 và phân bổ cụ thể | Không dùng tổng cash làm doanh thu |
| Thứ tự nghiệm thu | WBS-20 sau WBS-10 | Kiểm soát AC-07 sau AC-06 |

Các câu hỏi trên là đặc tả nghiệp vụ trước cấu hình. Một billing plan có ngày tháng chưa tự mô tả đủ điều kiện ghi nhận doanh thu. Một WBS có chi phí không tự trở thành performance obligation trong mọi giải pháp.

### 3.2. Ba lớp ánh xạ

~~~mermaid
flowchart TD
    A["HD-07 và quy tắc doanh thu"] --> B["TS: giờ thực làm và duyệt nội bộ"]
    B --> C["AC: khách nghiệm thu, điều kiện recognition"]
    C --> D["Sự kiện ghi nhận và bút toán doanh thu"]
    C --> E["Nguồn đủ điều kiện billing"]
    E --> F["INV: hóa đơn và phải thu"]
    D --> G["Đối chiếu doanh thu với khoản chưa lập hóa đơn"]
    F --> G
    F --> H["PAY và CM: thanh toán, giảm giá"]
    H --> I["Đối chiếu phải thu còn mở"]
    G --> J["Báo cáo theo kỳ, WBS và toàn dự án"]
    I --> J
~~~

Sơ đồ là mô hình kiểm chứng DV-07. Nó không tuyên bố mọi phiên bản SAP có một đối tượng AC với cùng tên hoặc cùng nút bấm.

### 3.3. Không dùng planned value thay actual recognition

BG-07 dự kiến 20 giờ là cơ sở kế hoạch. Đề nghị thêm 2 giờ chưa được duyệt không có trong bảng giờ. Không đưa 22 giờ vào chi phí, doanh thu hoặc hóa đơn của ca.

Tương tự, xung đột lịch NV-07 cần được giải quyết trong bản sao lập kế hoạch trước khi chốt, nhưng không tạo thêm giờ thực làm vào PS-07. Bài này giữ phép tính từ TS thực tế và AC đã có; không chuyển các thử nghiệm lập lịch thành giao dịch phát sinh.

## 4. Giải pháp SAP phải được chọn theo khả năng thực có

### 4.1. Billing không thay bộ máy recognition

SAP có các phạm vi billing dựa trên tài nguyên, billing plan và các giải pháp recognition khác nhau. Chọn hình thức billing trả lời cách tạo yêu cầu thanh toán; chọn recognition trả lời cách tính và ghi giá trị theo kỳ.

Resource-related billing có thể tổng hợp dữ liệu tài nguyên thành dynamic item theo DIP profile trong các phạm vi PS/CS tương ứng. Điều đó không tự chứng minh mọi tài nguyên được phép tính phí theo điều kiện khách nghiệm thu của DV-07. [SAP Help — Dynamic Items](https://help.sap.com/docs/SAP_ERP/b4174aff4a234ed5be928a10c60997fb/1ac8df533fbf424de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.latest)

Cần có kiểm soát để 5 giờ WBS-20 đã duyệt tháng 6 vẫn không trở thành doanh thu hoặc invoice tháng 6 khi toàn WBS-20 chưa được khách nghiệm thu.

### 4.2. Các hướng cần đánh giá

| Hướng giải pháp | Điểm mạnh cần kiểm tra | Điều không được mặc định |
| --- | --- | --- |
| Billing chuẩn kết hợp cơ chế accrual/recognition được cấu hình | Giữ chứng từ billing và kế toán cùng tham chiếu | Billing chuẩn tự lấy AC làm mốc doanh thu |
| Event-Based Revenue Recognition, EBRR | Tính/điều chỉnh theo sự kiện và đối tượng hỗ trợ | Một key T&M mặc định đáp ứng điều kiện nghiệm thu riêng của ca |
| Revenue Accounting and Reporting, RAR | Tách order, fulfillment, invoice và posting theo contract/POB | Cứ có WBS là tự có POB đúng thiết kế |
| Contract-Based/Universal Revenue Recognition theo phạm vi | Kết hợp xử lý hợp đồng với sự kiện dự án nếu có hỗ trợ | Có sẵn hoặc phù hợp mọi release/loại dự án |
| Mô phỏng sổ dịch vụ được kiểm soát | Tái hiện đúng quy tắc học tập khi thiếu chức năng tích hợp | Là bằng chứng đã cấu hình automation trong SAP |

Một dự án không cần bật đồng thời tất cả hướng. Nếu có nhiều engine, phải xác định phạm vi và quyền sở hữu doanh thu để tránh hai bộ máy cùng ghi nhận một sự kiện.

### 4.3. EBRR: xem recognition key và nguồn sự kiện

SAP cung cấp nhiều phương pháp EBRR theo loại customer project, như Time and Expenses, Fixed Price và Periodic Services; recognition key quyết định phương pháp dùng. [SAP Learning — Explaining Revenue Recognition Methods](https://learning.sap.com/courses/exploring-sales-intercompany-processes-in-sap-s-4hana-cloud-public-edition-professional-services/explaining-revenue-recognition-methods_c6dca6c7-0ef8-4eec-b07e-4844136a08e0)

Với DV-07, không chọn một key chỉ vì tên có “time” rồi kết luận đúng. Phải thử riêng: 20 giờ thực làm, 17 giờ duyệt nhưng AC-06 chỉ nghiệm thu 12 giờ. Nếu phương pháp đang dùng nhận doanh thu từ confirmation nội bộ chưa qua nghiệm thu, kết quả không đáp ứng quy tắc DV-07 dù phù hợp phạm vi chuẩn của phương pháp đó.

Việc chọn key và điều kiện nguồn cần được thiết kế theo chức năng được hỗ trợ. Nếu không thể biểu diễn điều kiện nghiệm thu trong scope đang có, phải ghi rõ giới hạn và chọn cách mô phỏng hoặc giải pháp phù hợp; không đổi dữ kiện ca để khớp một key có sẵn.

### 4.4. RAR: fulfillment và invoice là hai nhóm dữ liệu

SAP mô tả RAR nhận các sự kiện vận hành, quản lý contract/POB, invoice và fulfillment; recognized revenue được xác định từ fulfillment theo logic áp dụng. [SAP Learning — Introducing SAP Revenue Accounting and Reporting](https://learning.sap.com/courses/integrating-revenue-accounting-and-reporting-with-sap-brim/introducing-sap-revenue-accounting-and-reporting)

Có thể đánh giá hướng ánh xạ AC-06/AC-07 thành sự kiện fulfillment hợp lệ và INV-10/INV-20 thành invoice event riêng. Nhưng cấu trúc contract, POB, giá giao dịch, cách phân bổ và adapter phải được quyết định. Bài không giả định WBS-10 tương ứng đúng một POB chuẩn khi chưa có thiết kế.

Một dữ liệu billing đã đến không tự chứng minh fulfillment đúng đã đến. Phép thử đủ/lỗi của DV-07 ở phần sau dùng đúng điểm này để phân biệt chênh kỳ và mất dòng.

### 4.5. Universal Revenue Recognition là phạm vi riêng

SAP mô tả Universal Revenue Recognition cho customer project kết hợp EBRR và Contract-Based Revenue Recognition trong các kịch bản được hỗ trợ, với billing element và revenue contract/POB liên quan. [SAP Help — Universal Revenue Recognition for Customer Projects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/ff5d981154a1486ea554686564dfe32b.html?locale=en-US)

Đây là một khả năng cần đánh giá theo release, scope và dữ liệu của môi trường. Không gọi một bảng mô phỏng thủ công là Universal Revenue Recognition, và không giả định mọi customer project được xử lý như multiple-element arrangement.

### 4.6. Phương pháp mô phỏng được chọn trong bài

Để người học giải được DV-07 mà không phụ thuộc một hệ thống có license/cấu hình cụ thể, bài dùng **sổ dịch vụ đào tạo theo sự kiện**, liên kết hợp đồng, dự án, WBS, chứng từ và dòng.

Phương pháp:

1. Đọc TS/EX để ghi chi phí theo kỳ phát sinh.
2. Đọc AC đã nghiệm thu để ghi doanh thu và khoản chưa lập hóa đơn.
3. Đọc INV để chuyển khoản tương ứng sang phải thu, không ghi lại phần doanh thu đã có.
4. Đọc PAY để giảm phải thu theo phân bổ.
5. Đọc CM đã ký để giảm doanh thu và phải thu đúng kỳ.
6. Đối chiếu với các khóa chứng từ riêng và phát hiện thiếu/trùng.
7. Nếu thực hành SAP, ánh xạ các sự kiện vào cơ chế được hỗ trợ của hệ thống rồi lưu journal entry và log thực tế.

Các bút toán ở bài là mô hình kinh tế cho sổ này. Chúng chưa phải xác nhận đã vận hành EBRR, RAR hoặc posting tự động trong SAP. Mục tiêu kỹ thuật của bài học là giải thích và kiểm chứng, không giả lập một triển khai chưa tồn tại.

## 5. Dữ kiện DV-07 dùng cho bài

### 5.1. Hợp đồng và đối tượng

HD-07 của KH-07 bằng VND, bỏ qua thuế. Dự án PS-07 có:

- WBS-10: tư vấn.
- WBS-20: triển khai.
- Đơn giá bán: 1.000.000 VND/giờ.
- Chi phí nội bộ: 400.000 VND cho mỗi giờ thực làm.
- Chỉ giờ được duyệt và khách nghiệm thu mới được tính phí.
- Chi hộ được khách duyệt thu lại đúng giá.
- WBS-20 chỉ được nghiệm thu sau WBS-10.
- Chi phí ghi ở tháng phát sinh, không vốn hóa.
- Tranh chấp giá không tự đảo nghiệm thu.
- Chỉ giảm doanh thu khi hai bên ký giảm giá.
- Chốt tháng theo giờ Việt Nam.

BG-07 dự kiến 20 giờ. Hai giờ đề nghị thêm chưa duyệt không nằm trong bảng giờ, nên không đưa vào phép tính. Các biến thể ngân sách WBS, quyết toán và hồ sơ sửa chữa SC-07 thuộc các bản sao/ca khác; chúng không phải giao dịch của sổ PS-07 trong bài.

### 5.2. Lịch giao dịch liên quan

| Ngày năm 2026 | Chứng từ | Dữ kiện |
| --- | --- | --- |
| 25/06 | TS-10 | 12 giờ WBS-10, tất cả được duyệt |
| 26/06 | TS-20 | 8 giờ WBS-20, 5 giờ được duyệt, 3 giờ trả về vì thiếu biên bản |
| 28/06 | EX-07 | Chi hộ WBS-10 600.000 được thu lại; chi phí nội bộ WBS-20 400.000 tự chịu |
| 30/06 | AC-06 | Khách nghiệm thu 12 giờ WBS-10 và 600.000 chi hộ; hoãn toàn bộ WBS-20 |
| 02/07 | INV-10 | Lập hóa đơn cho AC-06 |
| 04/07 | TS-20R | Duyệt bổ sung đúng 3 giờ của TS-20, không thêm giờ làm hoặc chi phí |
| 05/07 | AC-07, INV-20 | Nghiệm thu và lập hóa đơn 8 giờ WBS-20 |
| 08/07 | PAY-07 | Khách trả 18.600.000: hết INV-10 và 6.000.000 của INV-20 |
| 12/07 | CM-07 | Hai bên duyệt giảm 500.000 cho INV-20; phần chưa trả còn lại vẫn phải thu |

Các chứng từ trong bảng có vai trò khác nhau. TS-20R là phê duyệt lại dữ liệu cũ, không phải một timesheet 3 giờ thực làm mới. CM-07 điều chỉnh giá trị, không tạo thêm giờ hoặc chi phí.

### 5.3. Các dữ liệu không được suy thêm

Không có dữ kiện trả tiền ngoài PAY-07, không có thuế, không có lãi chậm trả, không có thêm giờ làm để sửa hồ sơ và không có giảm giá nào ngoài CM-07. Không tự thêm chúng vào báo cáo.

Quy tắc “chi phí tính mỗi giờ thực làm, kể cả giờ phải sửa hồ sơ” có nghĩa nếu có giờ thực làm phát sinh thì phải ghi chi phí. Nhưng lịch TS-20R đã nêu rõ không phát sinh thêm giờ hoặc chi phí. Không tự dùng câu quy tắc chung để tạo 3 giờ mới tháng 7.

### 5.4. Hai trục thời gian phải giữ

- **Ngày nghiệp vụ/ghi nhận:** quyết định kỳ doanh thu, chi phí, hóa đơn hoặc tiền theo dữ kiện.
- **Ngày dữ liệu tới đích:** quyết định lúc một báo cáo tích hợp nhìn thấy sự kiện.

Một dòng ghi nhận 30/06 được nạp bù 03/07 vẫn cần giữ posting date nguồn 30/06 trong phép thử được nêu. Nếu môi trường thật không cho ghi về kỳ đã khóa, phải nêu phương pháp điều chỉnh được phê duyệt và cách tái trình bày báo cáo; không âm thầm đổi ngày nguồn.

## 6. Tháng 6: thực làm, duyệt và nghiệm thu chưa cùng số

### 6.1. Lượng giờ theo ba lớp

| Đối tượng | Thực làm tháng 6 | Được duyệt cuối tháng 6 | Khách nghiệm thu cuối tháng 6 |
| --- | ---: | ---: | ---: |
| WBS-10 | 12 giờ | 12 giờ | 12 giờ |
| WBS-20 | 8 giờ | 5 giờ | 0 giờ |
| Tổng PS-07 | 20 giờ | 17 giờ | 12 giờ |

20 giờ giải thích chi phí lao động. 17 giờ giải thích trạng thái duyệt nội bộ. 12 giờ là căn cứ tiền công được ghi doanh thu trong tháng 6 theo điều kiện của ca.

Nếu báo cáo dùng 17 × 1.000.000 = 17.000.000 làm doanh thu công tháng 6, nó đã bỏ điều kiện khách nghiệm thu của 5 giờ WBS-20. Nếu dùng 20.000.000, nó còn bỏ qua cả ba giờ chưa được duyệt.

### 6.2. Chi phí tháng 6

~~~text
Chi phí lao động WBS-10 = 12 × 400.000 = 4.800.000 VND
Chi hộ WBS-10 = 600.000 VND
Tổng chi phí WBS-10 = 5.400.000 VND

Chi phí lao động WBS-20 = 8 × 400.000 = 3.200.000 VND
Chi phí nội bộ WBS-20 tự chịu = 400.000 VND
Tổng chi phí WBS-20 = 3.600.000 VND

Tổng chi phí tháng 6 = 5.400.000 + 3.600.000
                    = 9.000.000 VND
~~~

Ba giờ của TS-20 bị trả về vẫn là giờ đã thực làm, nên chi phí của chúng đã nằm trong 3.200.000 VND lao động WBS-20. Không xóa chi phí chỉ vì khách chưa nghiệm thu hoặc hồ sơ chưa được duyệt.

Khoản 400.000 nội bộ WBS-20 không được thu lại không trở thành doanh thu. Khoản chi hộ 600.000 được khách duyệt vừa là chi phí vừa được thu lại theo quy tắc báo cáo của ca; không loại khỏi doanh thu/chi phí chỉ vì thu đúng giá.

### 6.3. Doanh thu tháng 6 theo AC-06

~~~text
Doanh thu công WBS-10 = 12 × 1.000.000 = 12.000.000 VND
Doanh thu chi hộ được nghiệm thu = 600.000 VND
Doanh thu tháng 6 = 12.600.000 VND
~~~

WBS-20 chưa được nghiệm thu nên doanh thu tháng 6 của WBS-20 bằng 0. Việc đã duyệt 5 giờ không làm phát sinh 5.000.000 doanh thu trong ca.

Tại 30/06:

~~~text
Hóa đơn tháng 6 = 0
Thu tiền tháng 6 = 0
Phải thu từ hóa đơn cuối tháng 6 = 0
Đã nghiệm thu chưa lập hóa đơn cuối tháng 6 = 12.600.000 VND
Lãi gộp tháng 6 = 12.600.000 − 9.000.000 = 3.600.000 VND
~~~

Doanh thu tháng 6 không bằng hóa đơn tháng 6 là kết quả đúng của lịch nghiệm thu trước billing. Nó không tự là lỗi dữ liệu.

### 6.4. Bút toán kinh tế trong sổ mô phỏng

Bài dùng nhãn tài khoản minh họa:

~~~text
Ghi chi phí tháng 6:
Nợ Chi phí PS-07/WBS tương ứng:       9.000.000
    Có Đối ứng chi phí đã xác định:   9.000.000

Ghi nhận theo AC-06:
Nợ Khoản đã nghiệm thu chưa hóa đơn:12.600.000
    Có Doanh thu WBS-10:            12.600.000
~~~

“Đối ứng chi phí đã xác định” không mặc định toàn bộ là tiền mặt hoặc phải trả nhà cung cấp. Lao động nội bộ và chi phí ngoài có thể có nguồn chứng từ/đối ứng khác nhau trong SAP. Tổng 9.000.000 chỉ thể hiện chi phí theo dữ kiện, không bịa phương thức thanh toán.

Phải giữ WBS-10 và WBS-20 ở chi tiết để đối chiếu. Không chỉ ghi một tổng PS-07 rồi mất cơ sở của margin từng WBS.

## 7. Tháng 7: hóa đơn của kỳ trước, nghiệm thu mới và giảm giá

### 7.1. Ngày 02/07 — INV-10 lập cho AC-06

INV-10 bằng 12.600.000 VND: 12.000.000 tiền công cộng 600.000 chi hộ. Đây là phần đã ghi doanh thu theo AC-06 ngày 30/06.

Mô hình kinh tế trực tiếp của sổ đào tạo:

~~~text
Nợ Phải thu KH-07:                    12.600.000
    Có Khoản đã nghiệm thu chưa hóa đơn:12.600.000
~~~

Doanh thu mới từ INV-10 trong tháng 7 bằng **0**. Khoản chưa hóa đơn giảm 12,6 triệu và phải thu tăng cùng lượng. Không ghi thêm Có doanh thu 12,6 triệu trên cùng mô hình trực tiếp.

### 7.2. Ngày 04/07 — TS-20R chỉ hoàn tất duyệt ba giờ cũ

TS-20R duyệt bổ sung ba giờ của TS-20, đưa tổng giờ được duyệt của WBS-20 lên 8. Không tạo thêm giờ thực làm hoặc chi phí tháng 7.

Tại thời điểm sau TS-20R nhưng trước AC-07, điều kiện duyệt đã đủ nhưng khách chưa nghiệm thu WBS-20. Không nhận doanh thu chỉ từ bước duyệt này.

### 7.3. Ngày 05/07 — AC-07 và INV-20

AC-07 nghiệm thu đủ 8 giờ WBS-20 sau WBS-10. Giá trị trước giảm:

~~~text
Doanh thu WBS-20 trước giảm = 8 × 1.000.000 = 8.000.000 VND
INV-20 ban đầu = 8.000.000 VND
~~~

Trong sổ sự kiện, có thể ghi hai bước cùng ngày để giữ vai trò chứng từ:

~~~text
Theo AC-07:
Nợ Khoản đã nghiệm thu chưa hóa đơn:8.000.000
    Có Doanh thu WBS-20:             8.000.000

Theo INV-20:
Nợ Phải thu KH-07:                   8.000.000
    Có Khoản đã nghiệm thu chưa hóa đơn:8.000.000
~~~

Cuối ngày, khoản chưa hóa đơn của phần này bằng 0. Có thể trình bày ròng Nợ phải thu/Có doanh thu 8 triệu khi giải thích cùng ngày, nhưng vẫn phải giữ cả AC-07 và INV-20 trong kiểm soát sự kiện; không coi một trong hai chứng từ là không cần thiết.

### 7.4. Ngày 08/07 — PAY-07

PAY-07 bằng 18.600.000 VND, phân bổ:

| Hóa đơn | Trước trả | Trả theo PAY-07 | Còn chưa trả sau PAY-07 |
| --- | ---: | ---: | ---: |
| INV-10 | 12.600.000 | 12.600.000 | 0 |
| INV-20 | 8.000.000 | 6.000.000 | 2.000.000 |
| Tổng | 20.600.000 | 18.600.000 | 2.000.000 VND |

~~~text
Nợ Tiền nhận theo PAY-07:18.600.000
    Có Phải thu KH-07:   18.600.000
~~~

PAY-07 không tạo thêm doanh thu. Khoản 2 triệu đang tranh chấp vẫn là phải thu theo quy tắc của ca, chưa tự giảm doanh thu 8 triệu đã được nghiệm thu.

Cách thể hiện partial payment hoặc residual item trong SAP có thể làm cấu trúc open item khác nhau. Phép đối chiếu của bài đo nghĩa vụ ròng chưa trả; khi thực hành phải ghi phương pháp clearing đã chọn và tham chiếu đúng invoice.

### 7.5. Ngày 12/07 — CM-07

Hai bên chấp thuận giảm 500.000 VND cho INV-20:

~~~text
Nợ Giảm doanh thu WBS-20:500.000
    Có Phải thu KH-07:   500.000
~~~

Sau giảm:

~~~text
Doanh thu thuần WBS-20 = 8.000.000 − 500.000 = 7.500.000 VND
INV-20 thuần = 7.500.000 VND
Phải thu INV-20 còn lại = 8.000.000 − 6.000.000 − 500.000
                        = 1.500.000 VND
~~~

Không giảm thêm 1.500.000 vì nó chưa được trả. CM-07 không tự đảo AC-07, không tạo lại chi phí và không làm INV-10 phát sinh doanh thu mới.

### 7.6. Kết quả tháng 7

~~~text
Doanh thu tháng 7 = 8.000.000 − 500.000 = 7.500.000 VND
Hóa đơn thuần tháng 7 = 12.600.000 + 8.000.000 − 500.000
                     = 20.100.000 VND
Thu tiền tháng 7 = 18.600.000 VND
Chi phí tháng 7 = 0 VND
Lãi gộp tháng 7 = 7.500.000 VND
Phải thu cuối tháng 7 = 1.500.000 VND
Đã nghiệm thu chưa hóa đơn cuối tháng 7 = 0 VND
~~~

Lãi gộp tháng 7 bằng doanh thu tháng 7 vì chi phí tương ứng đã phát sinh và được ghi tháng 6 đúng quy ước. Không chuyển 3,6 triệu chi phí WBS-20 sang tháng 7 để làm cho margin từng tháng giống margin cả WBS.

## 8. Nếu billing chuẩn ghi doanh thu: dùng cầu nối điều chỉnh rõ ràng

### 8.1. Không giả định mọi invoice SAP ghi Có khoản chưa hóa đơn

Bút toán trực tiếp ở mục 7 là mô hình kinh tế của sổ đào tạo. Trong một triển khai thực, billing chuẩn có thể ghi Nợ phải thu/Có tài khoản doanh thu billing, rồi engine recognition hoặc bước điều chỉnh có kiểm soát ghi phần điều chỉnh.

Vì vậy, không hướng dẫn đổi tùy ý tài khoản revenue account determination thành tài khoản chưa hóa đơn mà chưa kiểm tra giải pháp. Phải xác định đầy đủ các dòng của cơ chế đã chọn và kết quả ròng.

SAP mô tả EBRR sinh các recognition/adjustment posting gắn với các giao dịch của đối tượng hỗ trợ. Bài dùng nguyên tắc kiểm tra toàn chuỗi, không giả định đúng một loại journal entry cho mọi scenario. [SAP Help — Event-Based Revenue Recognition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/7fd9ad1108b94403a2871cf348d4b891.html?locale=en-US)

### 8.2. Cách trình bày thay thế cho INV-10

Giả định phương án triển khai được kiểm soát như sau:

1. Ngày 30/06 đã ghi theo AC-06: Nợ chưa hóa đơn/Có doanh thu 12,6 triệu.
2. Ngày 02/07 invoice chuẩn ghi Nợ phải thu/Có doanh thu billing 12,6 triệu.
3. Cùng chuỗi xử lý ngày 02/07 có điều chỉnh Nợ doanh thu billing/Có chưa hóa đơn 12,6 triệu.

~~~text
INV-10 — dòng billing:
Nợ Phải thu KH-07:           12.600.000
    Có Doanh thu billing:    12.600.000

INV-10 — dòng điều chỉnh:
Nợ Doanh thu billing:        12.600.000
    Có Khoản chưa hóa đơn:   12.600.000

Ảnh hưởng ròng ngày 02/07:
Nợ Phải thu KH-07:           12.600.000
    Có Khoản chưa hóa đơn:   12.600.000
Doanh thu mới ròng:                   0
~~~

Đây là phương án trình bày thay thế để giải thích hệ thống có các dòng billing và adjustment. **Không ghi thêm bút toán chuyển trực tiếp ở mục 7 vào cùng chuỗi**, vì sẽ chuyển khoản chưa hóa đơn hai lần.

Điều chỉnh phải được thực hiện bằng chức năng được hỗ trợ hoặc quy trình kế toán được phê duyệt trong môi trường thực. Bài không xác nhận một automatic adjustment đã tồn tại nếu người học chỉ làm mô phỏng.

### 8.3. Dấu hiệu nhận biết ghi nhận trùng

Nếu tháng 6 đã có 12,6 triệu từ AC-06 và tháng 7 lại ghi đủ 20,6 triệu từ hai invoice trước CM, sau giảm tổng doanh thu dự án sẽ bị tính:

~~~text
Sai: 12,6 + 12,6 + 8 − 0,5 = 32,7 triệu VND
Đúng:12,6 + 8 − 0,5 = 20,1 triệu VND
Phần trùng: 12,6 triệu VND của INV-10
~~~

Không xóa REV-06 chỉ để làm tổng dự án về 20,1 nếu mục tiêu là giữ đúng doanh thu tháng 6. Cần xử lý chính cơ chế invoice/adjustment tháng 7 để kết quả ròng của INV-10 bằng 0 doanh thu.

### 8.4. Hai phương pháp mô phỏng phải được gắn nhãn

| Phương pháp | Dòng khi INV-10 phát sinh | Điều phải chứng minh |
| --- | --- | --- |
| Mô hình chuyển trực tiếp | Nợ phải thu/Có chưa hóa đơn | Không Có doanh thu mới từ invoice |
| Mô hình billing và adjustment | Nợ phải thu/Có doanh thu; sau đó Nợ doanh thu/Có chưa hóa đơn | Cả hai dòng được xử lý, doanh thu ròng bằng 0 |

Một báo cáo cần lấy toàn bộ thành phần của phương pháp đã chọn. Nếu chỉ lấy dòng Có doanh thu của phương pháp thứ hai mà bỏ adjustment, báo cáo sai dù engine có thể đã tính đúng.

## 9. Đối chiếu theo kỳ, WBS và toàn dự án

### 9.1. Bảng kết quả bắt buộc của DV-07

Đơn vị: triệu VND. Doanh thu thuần và hóa đơn thuần đã trừ CM-07 đúng kỳ.

| Kỳ | Doanh thu | Hóa đơn thuần | Thu tiền | Chi phí | Lãi gộp | Phải thu cuối kỳ | Đã nghiệm thu chưa lập hóa đơn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tháng 6 | 12,6 | 0 | 0 | 9 | 3,6 | 0 | 12,6 |
| Tháng 7 | 7,5 | 20,1 | 18,6 | 0 | 7,5 | 1,5 | 0 |
| Cả dự án | 20,1 | 20,1 | 18,6 | 9 | 11,1 | 1,5 | 0 |

Doanh thu, hóa đơn, tiền và chi phí là **phát sinh** có thể cộng theo các kỳ không chồng lấn. Phải thu cuối kỳ và khoản chưa hóa đơn cuối kỳ là **số dư tại mốc**, lấy số dư cuối của thời gian cần báo cáo, không cộng tháng 6 với tháng 7.

### 9.2. Cầu nối doanh thu với billing

Trong phạm vi DV-07 không có khoản lập hóa đơn trước nghiệm thu và không có thay đổi khác:

~~~text
Doanh thu kỳ
= Hóa đơn thuần kỳ
+ Khoản đã nghiệm thu chưa hóa đơn cuối kỳ
− Khoản đã nghiệm thu chưa hóa đơn đầu kỳ
~~~

Áp dụng:

~~~text
Tháng 6: 0 + 12,6 − 0 = 12,6 triệu VND
Tháng 7: 20,1 + 0 − 12,6 = 7,5 triệu VND
Cả dự án: 20,1 + 0 − 0 = 20,1 triệu VND
~~~

Công thức này được giới hạn cho tập dữ kiện đã nêu. Nếu có advance billing, contract liability hoặc điều chỉnh khác, cần thêm các thành phần tương ứng và định nghĩa rõ dấu. Không lấy công thức giản lược làm quy tắc chung cho mọi revenue contract.

### 9.3. Cầu nối phải thu

~~~text
Phải thu cuối kỳ
= Phải thu đầu kỳ
+ Hóa đơn thuần kỳ
− Tiền dùng giảm phải thu trong kỳ
~~~

Tháng 7:

~~~text
0 + 20,1 − 18,6 = 1,5 triệu VND
~~~

Hóa đơn thuần đã trừ CM-07, nên không trừ 0,5 lần nữa trong cùng công thức. Nếu dùng hóa đơn gốc 20,6 thì phải tách dòng CM −0,5 một lần. Hai cách đều đúng khi không tính trùng.

### 9.4. Cầu nối lợi nhuận và tiền

~~~text
Lãi gộp dự án = Doanh thu thuần − Chi phí
             = 20,1 − 9 = 11,1 triệu VND
~~~

18,6 triệu thu tiền không phải lãi gộp và cũng không phải doanh thu thuần. Chênh doanh thu thuần 20,1 và tiền 18,6 là 1,5 triệu phải thu còn lại theo ca. Đừng giảm doanh thu xuống bằng tiền thu chỉ vì khách đang tranh chấp.

### 9.5. Theo WBS

| WBS | Doanh thu trước giảm | Giảm giá | Doanh thu thuần | Chi phí | Lãi gộp |
| --- | ---: | ---: | ---: | ---: | ---: |
| WBS-10 | 12,6 | 0 | 12,6 | 5,4 | 7,2 |
| WBS-20 | 8 | 0,5 | 7,5 | 3,6 | 3,9 |
| PS-07 | 20,6 | 0,5 | 20,1 | 9 | 11,1 |

WBS-10 có doanh thu/chi phí chi hộ 0,6 triệu nên khoản thu lại đúng giá không tạo lãi riêng. Lãi WBS-10 là 12 triệu tiền công trừ 4,8 triệu lao động = 7,2 triệu.

WBS-20 có chi phí 3,6 triệu ở tháng 6, doanh thu thuần 7,5 triệu ở tháng 7. Margin toàn WBS 3,9 triệu khác margin tháng 7 riêng lẻ 7,5 triệu vì phạm vi thời gian khác nhau.

### 9.6. Đối chiếu giờ không cộng sai

~~~text
Giờ thực làm PS-07 = 12 + 8 = 20 giờ
Giờ được duyệt cuối tháng 6 = 12 + 5 = 17 giờ
Giờ được nghiệm thu cuối tháng 6 = 12 giờ
Giờ được duyệt sau TS-20R = 20 giờ
Giờ được nghiệm thu sau AC-07 = 20 giờ
~~~

Không cộng 3 giờ TS-20R vào 20 để thành 23. Không cộng 2 giờ đề nghị chưa duyệt để thành 22. CM-07 giảm tiền, không làm tổng giờ thực làm giảm xuống.

## 10. Hình thức tính phí và lịch billing không tự quyết định recognition

### 10.1. Đối chứng tiền công trước giảm giá

DV-07 yêu cầu đối chứng riêng tiền công trước giảm giá cho ba cách thương mại, với chi hộ 600.000 tính riêng như nhau. Đây là các phương án đối chứng, không cộng vào ca chính.

| Phương án đối chứng | Tiền công trước giảm | Chi hộ tính riêng | Tổng trước giảm |
| --- | ---: | ---: | ---: |
| Theo giờ của ca chính: 20 × 1 triệu | 20 triệu | 0,6 triệu | 20,6 triệu VND |
| Theo hai mốc 12 và 8 triệu | 20 triệu | 0,6 triệu | 20,6 triệu VND |
| Trọn gói 19 triệu | 19 triệu | 0,6 triệu | 19,6 triệu VND |

Bảng chỉ so giá thương mại trước giảm. Không tự phân bổ trọn gói 19 triệu thành 11,4 và 7,6 triệu theo tỷ lệ 12/8 rồi gọi là dữ kiện hợp đồng. Muốn tính recognition theo từng mốc cho phương án trọn gói, cần quy tắc phân bổ và điều kiện hoàn thành được phê duyệt.

### 10.2. Billing plan điều khiển lịch, không miễn kiểm tra nghĩa vụ

Một milestone có thể là mốc được phép billing. Nó không tự chứng minh phương pháp recognition phải ghi doanh thu đúng bằng invoice của milestone đó trong mọi giải pháp.

Nguồn SAP RAR phân biệt planned invoice và actual invoiced amount theo billing plan trong phạm vi của sản phẩm. Các con số phục vụ những vai trò khác nhau và phải được đọc theo giải pháp. [SAP Help — Invoicing in Revenue Accounting and Reporting](https://help.sap.com/docs/SAP_REVENUE_ACCOUNTING_AND_REPORTING/fbe7271a976e48f0ba475bc569c4d77f/8e7cc453b767aa23e10000000a441470.html)

Trong DV-07, dù WBS-10 đã nghiệm thu ngày 30/06, hóa đơn INV-10 tới 02/07 mới phát sinh. Một lịch billing sau nghiệm thu không làm mất doanh thu tháng 6 theo quy ước đã chọn.

### 10.3. Time-and-material không đồng nghĩa mọi giờ thực làm đều có doanh thu

Tên hợp đồng T&M hoặc “tính theo giờ” chưa đủ. Ca này có hai chốt: được duyệt và được khách nghiệm thu. Giờ bị trả về vẫn có chi phí; giờ đã duyệt nhưng chưa nghiệm thu vẫn chưa tạo doanh thu.

Cấu hình billing theo nguồn tài nguyên cần giữ điều kiện loại/giữ chờ tài nguyên phù hợp. Nếu RRB tổng hợp được 20 giờ, người học vẫn phải giải thích tại sao AC-06 chỉ cho 12 giờ vào recognition/billing đủ điều kiện của thời điểm đó.

### 10.4. Không đổi phương pháp chỉ để khớp một báo cáo

Nếu áp một phương pháp POC theo chi phí, kết quả có thể khác quy tắc nghiệm thu của DV-07. Không sửa dự toán để engine cho ra 12,6 triệu rồi gọi đó là nghiệm thu-driven nếu engine thực chất vẫn tính POC.

Chọn phương pháp phải theo chính sách/thiết kế được xác định, với tiêu chí kiểm thử chứng minh đúng hành vi khi giờ, chi phí, nghiệm thu và billing lệch nhau. Một kết quả tình cờ đúng ở một dataset chưa đủ chứng minh phương pháp đúng.

## 11. Phân biệt khác kỳ hợp lệ với thiếu dữ liệu

### 11.1. Phạm vi phép thử tích hợp được cố định

DV-07 cung cấp **hai bản sao sổ dịch vụ**, một bản đủ và một bản lỗi. Phép thử này chỉ lấy:

~~~text
Dự án: PS-07
WBS: WBS-10
Năm: 2026
Khóa chi tiết: chứng từ và dòng
Khóa doanh thu: REV-06/10
Khóa hóa đơn chuyển phải thu: INV-10/10
Đơn vị: VND
Mỗi lượt chốt: 18:00 theo giờ Việt Nam
~~~

Không đưa AC-07, INV-20, TS-20R hoặc CM-07 của WBS-20 vào phép thử hai khóa. Không cộng bản đủ với bản lỗi thành tổng dự án.

Nguồn có:

- REV-06/10: 12.600.000 VND, ghi lúc 17:00 ngày 30/06 theo AC-06, posting date 30/06.
- INV-10/10: chuyển đúng 12.600.000 VND từ khoản chưa lập hóa đơn sang phải thu, lúc 09:00 ngày 02/07, posting date 02/07.
- Doanh thu mới từ INV-10/10 phải bằng 0 trong phương pháp mô phỏng của phép thử.

Ngày nạp không thay ngày hạch toán của hai dòng nguồn. Nếu chỉ lưu timestamp nạp rồi phân kỳ theo nó, báo cáo có thể đưa doanh thu tháng 6 sang tháng 7 sai với dữ kiện.

### 11.2. Bảng lượt nạp

| Bản sao | Lượt và ngày | Sự kiện | Dòng nguồn | Dòng ghi mới | Doanh thu tháng 6 tại đích |
| --- | --- | --- | ---: | ---: | ---: |
| Đủ | OK-1, 30/06 | Nạp REV-06/10 | 1 | 1 | 12.600.000 |
| Đủ | OK-2, 02/07 | Nạp INV-10/10 | 1 | 1 | 12.600.000 |
| Lỗi | ERR-1, 30/06 | Dừng trước khi ghi REV-06/10 | 1 | 0 | 0 |
| Lỗi | ERR-2, 02/07 | Chỉ nạp INV-10/10 | 1 | 1 | 0 |
| Lỗi | FIX-1, 03/07 | Nạp bù REV-06/10 | 1 | 1 | 12.600.000 |
| Lỗi | FIX-2, 03/07 | Đọc lại cùng khóa sau FIX-1 | 1 | 0 | 12.600.000 |

Các giá trị ở cột cuối là kết quả của từng bản tại từng lượt, không phải doanh thu tăng thêm cần cộng. Không cộng 12,6 ở OK-1 với 12,6 ở OK-2 thành 25,2.

### 11.3. Bản đủ: lệch kỳ nhưng không thiếu

Tại 18:00 ngày 30/06, OK-1 đã ghi REV-06/10. Bản đủ có doanh thu tháng 6 là 12,6 triệu, hóa đơn tháng 6 bằng 0 và khoản chưa hóa đơn cuối tháng 6 là 12,6 triệu.

Tại 18:00 ngày 02/07, OK-2 ghi INV-10/10. Doanh thu tháng 6 vẫn 12,6 triệu. INV-10/10 chuyển khoản đã ghi nhận sang phải thu, không tạo doanh thu tháng 7 cho phần này.

Khác nhau giữa tháng nghiệm thu và tháng hóa đơn là lịch nghiệp vụ đúng. Không “sửa” bằng cách dời REV-06 về ngày INV-10 hoặc ghi doanh thu lần nữa khi invoice tới.

### 11.4. Bản lỗi: có hóa đơn vẫn thiếu dòng doanh thu

ERR-1 có một dòng nguồn nhưng chưa ghi dòng mới, doanh thu tháng 6 tại đích bằng 0. Đây là dữ kiện thất bại trước khi ghi REV-06/10, không phải điều kiện doanh thu chưa đạt: AC-06 đã có và nguồn đã ghi.

ERR-2 nạp invoice thành công, nhưng REV-06/10 vẫn vắng. Doanh thu tháng 6 tại đích vẫn 0. Hai bản đều có hóa đơn tháng 6 bằng 0, nên chỉ so cột hóa đơn tháng 6 không thể phân biệt bản đúng với bản lỗi.

Không coi invoice tháng 7 là cách bù doanh thu thiếu tháng 6. Theo ngữ nghĩa của dòng INV-10/10, doanh thu nó mang vào phép thử phải bằng 0. Nếu đổi mapping invoice để ghi Có doanh thu 12,6 triệu nhằm che dòng thiếu, kỳ doanh thu sẽ sai và khi REV được nạp bù có thể bị trùng.

### 11.5. Cách phát hiện bằng hai khóa và ngữ nghĩa

Trước phát hành báo cáo:

| Kiểm tra | Bản đủ sau OK-2 | Bản lỗi sau ERR-2 |
| --- | --- | --- |
| Có REV-06/10 đúng khóa? | Có | Không |
| REV đúng amount và posting date? | 12,6 triệu, 30/06 | Thiếu nên không đạt |
| Có INV-10/10 đúng khóa? | Có | Có |
| INV có doanh thu mới bằng 0? | Phải đạt | Vẫn phải đạt |
| Doanh thu tháng 6? | 12,6 triệu | 0, không đạt dữ kiện nguồn |
| Hóa đơn tháng 6? | 0 | 0 |
| Đủ điều kiện phát hành báo cáo của phép thử? | Chỉ khi các kiểm tra đều đạt | Chưa đạt |

Đủ số lượng dòng cũng chưa chắc đúng. Hai dòng đều là INV-10 trùng nhau không thể thay cho một REV và một INV. Phải kiểm tra loại sự kiện, khóa, giá trị, ngày và tác động.

### 11.6. FIX-1: nạp bù đúng dòng nguồn

Ngày 03/07, nạp bù REV-06/10 vào đúng bản lỗi:

- Giữ khóa PS-07/WBS-10/năm 2026/REV-06/10.
- Giữ amount 12.600.000 VND.
- Giữ posting date nguồn 30/06 trong sổ mô phỏng.
- Giữ thời điểm nạp bù 03/07 như một mốc kiểm soát riêng.
- Không tạo thêm INV-10.
- Không đổi doanh thu của INV-10/10 khỏi 0.
- Đọc lại báo cáo tháng 6 và kiểm tra chuỗi hai sự kiện.

Sau FIX-1, doanh thu tháng 6 ở bản lỗi thành 12,6 triệu, khớp nguồn. Đây là bù dữ liệu thiếu, không phải thêm doanh thu mới tháng 7.

Trong SAP production, nếu cần sửa số liệu một kỳ đã khóa, cách xử lý phải theo quy trình đóng kỳ và quyền được phê duyệt. Phép thử DV-07 là sổ mô phỏng giữ ngày nguồn để kiểm tra tính đầy đủ; không cho phép tự ý mở kỳ hoặc backdate trên hệ thống thật.

### 11.7. FIX-2: đọc lại không ghi trùng

FIX-2 đọc lại cùng khóa sau FIX-1: dòng nguồn 1, dòng mới 0, doanh thu tháng 6 vẫn 12,6 triệu. Đây là kết quả mong đợi của kiểm soát chống ghi trùng, không phải mất dữ liệu.

Để phân biệt với ERR-1, cần kiểm tra khóa đích đã tồn tại và dữ liệu đã khớp. Cùng con số “ghi mới 0” có hai ý nghĩa khác nhau:

| Lượt | Dòng mới bằng 0 vì | Kết luận |
| --- | --- | --- |
| ERR-1 | Dừng trước khi ghi, khóa doanh thu còn thiếu | Lỗi thiếu dữ liệu |
| FIX-2 | Khóa đã có từ FIX-1, đọc lại không tạo thêm | Kiểm soát trùng hoạt động đúng |

Không dùng tổng inserted row đơn lẻ làm chỉ tiêu thành công. Cần thêm existing/matched/error theo khả năng của công cụ và đối chiếu khóa nghiệp vụ.

### 11.8. Pseudocode kiểm tra trong mô phỏng

~~~text
Với từng dòng nguồn thuộc PS-07/WBS-10/năm 2026:
    key = dự án + WBS + năm + chứng từ + dòng
    nếu key chưa có tại đích:
        kiểm tra loại sự kiện, amount, posting date và tác động
        ghi đúng một dòng
    nếu key đã có và nội dung khớp:
        xác nhận đã có, không ghi dòng mới
    nếu key đã có nhưng nội dung khác:
        ghi nhận xung đột để xử lý, không âm thầm cộng hoặc ghi đè

Trước phát hành:
    yêu cầu có đúng hai khóa REV-06/10 và INV-10/10
    yêu cầu REV-06/10 đưa doanh thu tháng 6 lên 12.600.000
    yêu cầu doanh thu mới từ INV-10/10 bằng 0
    yêu cầu không có dữ liệu WBS-20 hoặc bản sao khác trong tập thử
~~~

Pseudocode là đặc tả kiểm thử, không phải mã SAP hoặc API được phát hành. Nếu giao diện thực tế có version/correction event, cần áp quy tắc cập nhật của giao diện đó thay vì xử lý mọi thay đổi là trùng.

## 12. Kiểm tra giải pháp recognition đã được cấu hình hay chỉ đang mô phỏng

### 12.1. Hồ sơ tối thiểu của giải pháp áp dụng

~~~text
Tên giải pháp và release:
Phạm vi dự án/hợp đồng:
Đối tượng giữ doanh thu: WBS/billing element/POB/đối tượng khác
Phương pháp hoặc recognition key:
Nguồn sự kiện được tính doanh thu:
Cách xác nhận nghiệm thu AC:
Cách đưa invoice và credit memo vào cơ chế:
Tài khoản và bút toán accrued/deferred/adjustment:
Cách xử lý invoice của kỳ đã ghi nhận:
Các bước đóng kỳ/revaluation cần chạy:
Quy tắc giữ source key, ngày và chống trùng:
Ứng dụng/log/báo cáo dùng để đối chiếu:
Phần tự động, phần kiểm soát thủ công và giới hạn:
~~~

Nếu không điền được các dòng này, không ghi “SAP tự nhận theo nghiệm thu” trong tài liệu vận hành. Ghi rõ mô phỏng và dữ liệu đầu vào để người học biết điều đã được chứng minh.

### 12.2. Truy từ kết quả đến sự kiện

Với EBRR theo scope được hỗ trợ, xem recognized revenue/cost và adjustment theo đối tượng dự án, rồi truy về nguồn. Event-Based Revenue Recognition - Projects cung cấp chức năng phân tích giá trị recognition cho các loại dự án trong phạm vi. [SAP Help — Event-Based Revenue Recognition - Projects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/4279c0edb8934bd3880e81679bcb2dc6.html)

Với RAR, Revenue Schedule và Revenue Explanation giúp xem recognized/open/posted revenue, fulfillment date/quantity/document và các thay đổi liên quan theo contract/POB. [SAP Help — Verification and Explanations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/cbc1b43d78464e48ad8b14e0887ba1e0.html?locale=en-US&state=PRODUCTION&version=2023.latest)

Với sổ mô phỏng, báo cáo phải có cùng khả năng giải thích tối thiểu: vì sao 12,6 triệu ở tháng 6, vì sao INV-10 có doanh thu mới 0, và vì sao tháng 7 chỉ có 7,5 triệu thuần.

### 12.3. Real-time không bỏ qua period-end

Một giao dịch có thể tạo recognition real-time, nhưng thay đổi kế hoạch hoặc một số cập nhật không có source document có thể cần period-end run theo sản phẩm. Tài liệu SAP nêu báo cáo trong kỳ cần các bước đóng kỳ phù hợp để hoàn chỉnh kết quả trong phạm vi EBRR. [SAP Help — Event-Based Revenue Recognition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/7fd9ad1108b94403a2871cf348d4b891.html?locale=en-US)

Hãy ghi các bước thực sự cần cho giải pháp đang dùng. Không ghi chung “real-time nên không cần closing” hoặc tự thêm batch không tồn tại. Phép thử DV-07 vẫn cần chốt 18:00 và kiểm tra dữ liệu đến đúng thời điểm, dù phương pháp là tự động hay mô phỏng.

### 12.4. Kiểm tra credit memo theo đúng cơ chế

Trong RAR, SAP mô tả một số luồng credit/debit memo có thể điều chỉnh contractual price và tạo invoice RAI khi các điều kiện integration được đáp ứng. Đây không phải cam kết mọi credit memo tự tác động mọi POB. [SAP Help — Integrating Credit/Debit Memos into Revenue Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/324d628a8043403ab3ba28137c4b6b48.html)

Đối với CM-07, cần kiểm chứng nó giảm đúng WBS-20/INV-20 500.000, giảm doanh thu tháng 7 và phải thu, không làm REV-06 hoặc AC-06 của WBS-10 bị đảo. Dữ liệu liên kết là phần của tiêu chí nghiệm thu.

## 13. Các sai lệch thường gặp và cách xác định nguyên nhân

| Quan sát | Cần kiểm tra | Kết luận hoặc hướng xử lý đúng |
| --- | --- | --- |
| Tháng 6 có 0 hóa đơn nhưng doanh thu 12,6 triệu | AC-06 và REV-06/10 | Đúng quy tắc nghiệm thu trước billing nếu dữ liệu đầy đủ |
| Tháng 6 doanh thu công 17 triệu | Nguồn tính dựa 17 giờ duyệt hay 12 giờ nghiệm thu? | Đã dùng duyệt nội bộ thay nghiệm thu nếu không có căn cứ khác |
| Tháng 6 doanh thu công 20 triệu | TS và AC có được phân biệt không? | Không phải mọi giờ thực làm đều đủ điều kiện của ca |
| Tháng 7 doanh thu thêm 12,6 từ INV-10 | Mapping invoice, adjustment và REV-06 | Có nguy cơ ghi trùng doanh thu kỳ trước |
| Tháng 7 có 1,2 triệu chi phí do TS-20R | Có giờ mới thật không? | Sai nếu chỉ duyệt ba giờ cũ đúng dữ kiện |
| Cuối tháng 7 phải thu 2 triệu | CM-07 đã được áp dụng đúng chưa? | Nếu thiếu CM, bù đúng khoản giảm 0,5, còn 1,5 |
| Doanh thu tự giảm 2 triệu khi phát sinh tranh chấp | Có thỏa thuận giảm giá hay chỉ chậm trả? | Không có căn cứ giảm tự động theo DV-07 |
| Dự án còn AR 1,5 nhưng trạng thái kỹ thuật đóng | Phân biệt kỹ thuật dự án với nghĩa vụ thu tiền | Tiếp tục theo dõi AR độc lập |
| Bản đủ và bản lỗi đều có billing tháng 6 bằng 0 | Có kiểm tra REV-06/10 không? | Billing bằng nhau không chứng minh revenue data đủ |
| FIX-2 inserted 0 | Khóa đã có hay nạp thất bại? | Đọc khóa và dữ liệu, không suy chỉ từ inserted count |
| Doanh thu tháng 6 tăng khi nạp INV tháng 7 | Phân loại event, posting date và cách tổng hợp | Invoice không được ghi lại recognition đã có |
| Chi phí tháng 6 giảm để bù margin WBS-20 tháng 7 | Có vốn hóa/hoãn chi phí trái quy tắc không? | Giữ chi phí tháng phát sinh của ca |
| Tổng cuối kỳ cộng thành 12,6 + 0 khoản chưa hóa đơn | Số dư hay phát sinh? | Toàn dự án lấy số dư cuối 0, không cộng số dư |
| Revenue từ hai engine tăng gấp đôi | Phạm vi EBRR/RAR/mô phỏng có chồng lấn không? | Xác định một cơ chế chịu trách nhiệm, đối chiếu các adjustment |
| Thêm 2 giờ đề nghị vào giá trị thực tế | Đề nghị đã duyệt và có TS/AC chưa? | Không nằm trong dữ kiện thực tế của ca |

### 13.1. Sai định nghĩa khác với thiếu dữ liệu

Nếu báo cáo tính doanh thu theo invoice date, tháng 6 bằng 0 và tháng 7 bằng 20,1 triệu. Có thể báo cáo đó đang đo **hóa đơn thuần**, nhưng không đáp ứng chỉ tiêu **doanh thu theo nghiệm thu DV-07**.

Nếu báo cáo đã định nghĩa đúng theo nghiệm thu nhưng thiếu REV-06/10 do ERR-1, đây là thiếu dữ liệu. Hai lỗi cần cách xử lý khác: sửa định nghĩa/mapping cho lỗi thứ nhất; bù đúng sự kiện thiếu cho lỗi thứ hai.

### 13.2. Sai khóa có thể bị tổng tiền che khuất

Một dòng 12,6 triệu ghi vào PS-08 hoặc WBS-20 không thay cho REV-06/10 của PS-07/WBS-10, dù tổng toàn hệ thống vẫn có 12,6 triệu.

Đối chiếu theo dự án, WBS, năm, chứng từ và dòng trước khi cộng. Trong thực tế có nhiều hệ thống nguồn, cần thêm source system và các trường định danh thích hợp của giao diện; không làm mất tính duy nhất của business key.

### 13.3. Không dùng cash để sửa revenue

PAY-07 18,6 triệu chưa bằng doanh thu thuần dự án 20,1 vì còn AR 1,5. Giảm revenue về 18,6 để “khớp bank” sẽ bỏ nghĩa vụ còn mở và trái dữ kiện giảm giá.

Ngược lại, tiền thu trước một nghiệm thu trong hợp đồng khác không tự tạo doanh thu chỉ vì đã có cash. Phải xét điều kiện hợp đồng và cách xử lý khoản nhận trước của giải pháp đó. Bài không thêm một giao dịch nhận trước vào DV-07.

### 13.4. Không tự suy mất khả năng thu hồi từ tranh chấp giá

DV-07 đã quy định phần còn lại là phải thu. Bài không có dữ kiện để ghi dự phòng, xóa nợ hoặc giảm thêm doanh thu ngoài CM-07.

Nếu môi trường thực cần đánh giá tổn thất tín dụng, đó là một quy trình riêng với dữ liệu và chính sách liên quan. Không thay CM-07 bằng một bút toán giảm tùy ý hoặc coi tranh chấp là cancellation dịch vụ.

## 14. Bằng chứng để nghiệm thu báo cáo

### 14.1. Ma trận chứng từ–tác động

| Chứng từ | Tác động chính trong ca | Không tự tạo |
| --- | --- | --- |
| TS-10 | 12 giờ thực làm, duyệt đủ, chi phí lao động 4,8 triệu tháng 6 | Doanh thu nếu chưa có AC tương ứng |
| TS-20 | 8 giờ thực làm, chi phí 3,2 triệu tháng 6; trạng thái duyệt 5/3 | Doanh thu tháng 6 cho WBS-20 |
| EX-07 | Chi phí WBS-10 0,6, WBS-20 0,4 triệu tháng 6 | Thu lại 0,4 triệu tự chịu |
| AC-06 | Doanh thu và khoản chưa hóa đơn 12,6 triệu tháng 6 | Hóa đơn tháng 6 |
| INV-10 | Hóa đơn/phải thu 12,6 triệu tháng 7; giảm khoản chưa hóa đơn | Doanh thu mới 12,6 triệu tháng 7 |
| TS-20R | Duyệt ba giờ cũ tháng 7 | Thêm 3 giờ hoặc 1,2 triệu chi phí |
| AC-07 | Doanh thu 8 triệu WBS-20 tháng 7 | Tiền đã nhận |
| INV-20 | Hóa đơn/phải thu 8 triệu tháng 7 | Thêm doanh thu lần hai ngoài AC-07 |
| PAY-07 | Thu 18,6 triệu và giảm nghĩa vụ theo phân bổ | Doanh thu mới |
| CM-07 | Giảm revenue và phải thu 0,5 triệu tháng 7 | Đảo AC-07 hoặc giảm thêm phần đang tranh chấp |

Bảng là ngữ nghĩa của sổ mô phỏng. Nếu thực hành dùng các bút toán billing và adjustment, phải đối chiếu **ảnh hưởng ròng** về các tác động trong bảng.

### 14.2. Bộ dữ liệu báo cáo phải có

| Nhóm | Trường cần giữ |
| --- | --- |
| Hợp đồng | HD-07, KH-07, quy tắc recognition và giá |
| Đối tượng | PS-07, WBS-10/WBS-20, tham chiếu billing element/POB nếu áp dụng |
| Sự kiện | TS, EX, AC, INV, PAY, CM; chứng từ và dòng |
| Thời gian | Ngày phát sinh, posting date, thời điểm nguồn và nạp, múi giờ |
| Lượng | Giờ thực làm, giờ duyệt, giờ nghiệm thu và nguồn của từng loại |
| Giá trị | Doanh thu, chi phí, hóa đơn, khoản chuyển, payment, giảm giá |
| Số dư | Phải thu và chưa hóa đơn theo mốc chốt |
| Kiểm soát tích hợp | Bản sao, lượt, source row, new row, khóa đã khớp, lỗi/xung đột |
| Bằng chứng SAP | Journal entry, posting status, log/recognition explanation theo giải pháp |
| Quy trình | Người duyệt, chứng cứ nghiệm thu và thỏa thuận giảm giá |

Không trộn timestamp nạp với posting date trong một trường “ngày” không có định nghĩa. Cần biết một sự kiện thuộc kỳ nào và nó đã có mặt tại báo cáo lúc nào.

### 14.3. Mẫu kết luận tháng 6

~~~text
Phạm vi: HD-07/KH-07/PS-07, WBS-10 và WBS-20, tháng 6/2026.
Quy tắc: doanh thu khi khách nghiệm thu; chi phí khi phát sinh, không vốn hóa.
Giờ: 20 thực làm, 17 duyệt, 12 được khách nghiệm thu.
Doanh thu: 12,6 triệu theo AC-06.
Hóa đơn: 0; thu tiền: 0; phải thu: 0.
Chi phí: WBS-10 5,4 và WBS-20 3,6, tổng 9 triệu.
Lãi gộp: 3,6 triệu.
Đã nghiệm thu chưa hóa đơn cuối kỳ: 12,6 triệu.
Bằng chứng: TS/EX/AC và dòng recognition đúng kỳ.
Giải pháp: nêu engine và phương pháp thực tế hoặc sổ mô phỏng đã chọn.
~~~

Nếu bản báo cáo là bản lỗi sau ERR-1, không dùng mẫu kết luận đủ dữ liệu này như kết quả đạt. Cần ghi doanh thu đích 0, thiếu REV-06/10 và chặn phát hành theo điều kiện kiểm thử.

### 14.4. Mẫu kết luận cuối tháng 7

~~~text
Doanh thu tháng 7: AC-07 8 triệu trừ CM-07 0,5 = 7,5 triệu.
INV-10 mang doanh thu mới ròng bằng 0; chuyển 12,6 triệu chưa hóa đơn sang AR.
Hóa đơn thuần tháng 7: INV-10 12,6 + INV-20 8 − CM-07 0,5 = 20,1 triệu.
Thu tiền: 18,6 triệu, phân bổ hết INV-10 và 6 triệu của INV-20.
Phải thu còn mở: 1,5 triệu tại INV-20.
Chưa hóa đơn cuối kỳ: 0.
Chi phí tháng 7: 0; TS-20R không tạo thêm chi phí.
Doanh thu/chi phí/lãi gộp toàn dự án: 20,1 / 9 / 11,1 triệu.
~~~

### 14.5. Vai trò phối hợp

| Vai trò | Trách nhiệm cần giữ |
| --- | --- |
| Chủ hợp đồng/dịch vụ | Xác nhận điều kiện nghiệm thu, giá và giảm giá |
| Quản lý dự án | Liên hệ WBS, giờ, chi phí và phần còn chờ |
| Chủ timesheet/chi phí | Phân biệt thực làm, duyệt và sửa hồ sơ |
| Billing/SD | Nguồn đủ điều kiện, invoice và credit memo đúng tham chiếu |
| Revenue accountant | Phương pháp recognition, bút toán/adjustment và kỳ |
| FI-AR | Phải thu, phân bổ payment và clearing |
| Tích hợp/dữ liệu | Đủ khóa, đúng ngày, chống trùng và bù dữ liệu thiếu |
| Chủ báo cáo | Định nghĩa chỉ tiêu, bản sao, mốc chốt và bằng chứng phát hành |

Không để một nhóm tự đổi điều kiện hợp đồng chỉ để số liệu báo cáo khớp. Khi có khác biệt, giao việc theo loại vấn đề: nghiệp vụ, phương pháp, dữ liệu thiếu hay cách tổng hợp.

## 15. Ma trận kiểm thử đề xuất

Các ca là tiêu chí kiểm thử trên môi trường phù hợp, chưa phải báo cáo đã chạy SAP.

| Mã | Tình huống | Kết quả phải chứng minh |
| --- | --- | --- |
| T01 | Cuối tháng 6 có 20 giờ làm, 17 giờ duyệt, AC 12 giờ | Doanh thu công 12 triệu, không lấy 17 hoặc 20 |
| T02 | EX-07 có 0,6 chi hộ và 0,4 tự chịu | Chi phí đúng WBS, chỉ 0,6 được thu lại |
| T03 | WBS-20 có 5 giờ duyệt nhưng hoãn nghiệm thu | Doanh thu WBS-20 tháng 6 bằng 0 |
| T04 | Chi phí toàn bộ giờ làm tháng 6 | Lao động 8 triệu, tổng chi phí 9 triệu |
| T05 | AC-06 không có invoice tháng 6 | Revenue/unbilled 12,6; AR 0 |
| T06 | INV-10 ngày 02/07 | Doanh thu mới ròng 0; unbilled giảm và AR tăng 12,6 |
| T07 | TS-20R duyệt ba giờ cũ | Tổng giờ thực làm vẫn 20; chi phí tháng 7 bằng 0 |
| T08 | AC-07 và INV-20 cùng ngày | Revenue 8 và billing 8, không ghi revenue 16 |
| T09 | PAY-07 | Phân bổ 12,6 cho INV-10 và 6 cho INV-20; còn AR 2 trước CM |
| T10 | Tranh chấp trước CM | Không tự giảm revenue hoặc đảo AC |
| T11 | CM-07 đã ký | Giảm 0,5 đúng WBS-20/kỳ; AR còn 1,5 |
| T12 | Bảng kỳ đầy đủ | Tháng 6 12,6 revenue/9 cost; tháng 7 7,5 revenue/0 cost |
| T13 | Báo cáo WBS | WBS-10 margin 7,2; WBS-20 margin 3,9 |
| T14 | Cộng kỳ | Phát sinh cộng đúng; số dư lấy cuối kỳ, không cộng |
| T15 | Hai bản sao sau OK-2/ERR-2 | Billing tháng 6 cùng 0 nhưng phát hiện thiếu REV ở bản lỗi |
| T16 | FIX-1 | Bù đúng REV-06/10, revenue tháng 6 12,6, INV revenue 0 |
| T17 | FIX-2 | New row 0 vì đã khớp, không tạo trùng revenue |
| T18 | Chọn giải pháp mặc định dựa confirmation | Phát hiện không đạt nếu nhận revenue trước AC trái DV-07 |
| T19 | Phương pháp billing cộng adjustment | Toàn chuỗi INV-10 có revenue ròng 0, không thêm chuyển trực tiếp |
| T20 | Đối chứng theo mốc/trọn gói | Tiền công trước giảm 20/19; chi hộ 0,6 riêng; không cộng vào ca chính |

### 15.1. Tiêu chí riêng khi triển khai trên SAP

Ngoài số liệu, phải có bằng chứng giải pháp:

- Đúng recognition object và phương pháp/key.
- AC được ánh xạ hoặc kiểm soát đúng điều kiện của hợp đồng.
- Nguồn invoice và fulfillment được phân biệt.
- Có journal entry hoặc báo cáo giải thích recognition theo kỳ.
- Các adjustment và bước closing cần thiết đã hoàn thành.
- Không có hai cơ chế cùng tạo một doanh thu.
- CM và payment tác động đúng miền, không bị lẫn.
- Khóa source, posting date và dấu vết xử lý lại được giữ.

Nếu chỉ có bảng tính mô phỏng, báo cáo kết quả là “mô phỏng khớp DV-07”, không ghi “đã cấu hình SAP recognition thành công”. Người học cần biết phạm vi bằng chứng để không sử dụng kết quả vượt giới hạn.

## 16. Bài tập tự luyện

Các bài dùng đúng dữ kiện DV-07 và phép thử hai bản sao đã nêu. Làm phần đề trước khi xem đáp án. Đơn vị tiền trong câu hỏi là VND, trừ khi nêu triệu VND.

1. Nêu sự khác biệt giữa giờ thực làm, giờ duyệt nội bộ và giờ được khách nghiệm thu. Tại 30/06, mỗi loại của toàn PS-07 là bao nhiêu?

2. Vì sao không ghi doanh thu tháng 6 cho 5 giờ WBS-20 đã được duyệt? Vì sao 3 giờ bị trả về vẫn có chi phí tháng 6?

3. Tính chi phí lao động, chi phí ngoài lao động và tổng chi phí tháng 6. Tách WBS-10 và WBS-20.

4. Tính doanh thu tháng 6, hóa đơn tháng 6, khoản chưa hóa đơn và phải thu cuối tháng 6. Điều nào chứng minh chênh revenue và invoice là hợp lệ?

5. INV-10 ngày 02/07 bằng 12.600.000. Theo phương pháp chuyển trực tiếp của sổ mô phỏng, hãy nêu bút toán kinh tế và doanh thu mới tháng 7 của invoice này.

6. Nếu hệ thống billing ghi Có doanh thu 12.600.000 cho INV-10, trong phương pháp billing cộng adjustment cần bút toán điều chỉnh nào để kết quả ròng đúng? Có được ghi thêm bút toán chuyển trực tiếp nữa không?

7. TS-20R duyệt ba giờ vào ngày 04/07. Tính tổng giờ thực làm dự án và chi phí mới từ TS-20R. Vì sao không ra 23 giờ và 1.200.000 chi phí tháng 7?

8. AC-07 và INV-20 cùng ngày 05/07 cho 8 giờ. Tính revenue và invoice trước giảm; giải thích vì sao không ghi doanh thu 16.000.000.

9. Phân bổ PAY-07 18.600.000 đúng dữ kiện. Tính AR từng invoice sau trả và trước CM-07. Phần đang tranh chấp có tự làm giảm revenue không?

10. CM-07 được ký ngày 12/07 giảm 500.000. Tính doanh thu thuần WBS-20, hóa đơn thuần INV-20 và phải thu còn lại. Có giảm thêm 1.500.000 vì chưa thu không?

11. Tính đầy đủ bảng tháng 6 và tháng 7: revenue, invoice thuần, cash, cost, gross profit, AR cuối kỳ và đã nghiệm thu chưa hóa đơn.

12. Tính doanh thu, chi phí và lãi gộp cả PS-07, riêng WBS-10 và WBS-20. Giải thích vì sao margin tháng 7 của WBS-20 có thể khác margin cả WBS.

13. Dùng công thức revenue bằng invoice thuần cộng biến động khoản chưa hóa đơn để kiểm tra tháng 6 và tháng 7. Nêu giới hạn công thức trong phạm vi ca.

14. Vì sao không cộng khoản chưa hóa đơn cuối tháng 6 12,6 triệu với cuối tháng 7 0 rồi ghi số dư cả dự án 12,6 triệu? Số dư cuối dự án đúng là bao nhiêu?

15. So tiền công trước giảm của phương án theo giờ, theo mốc 12/8 triệu và trọn gói 19 triệu; cộng riêng chi hộ 0,6 triệu để đối chứng tổng trước giảm. Có đủ dữ kiện để tự phân bổ trọn gói 19 triệu vào hai tháng không?

16. Trong bản đủ, OK-1 và OK-2 đều hiển thị revenue tháng 6 12,6 triệu. Có cộng hai số thành 25,2 không? Tác động của OK-2 là gì?

17. Sau ERR-2, invoice INV-10/10 đã có nhưng revenue tháng 6 tại đích bằng 0. Đây có chỉ là lệch kỳ nghiệm thu/billing không? Hai khóa cần kiểm tra là gì?

18. FIX-1 nạp bù REV-06/10 ngày 03/07. Ngày hạch toán và giá trị cần giữ là gì? FIX-2 đọc lại source row 1/new row 0 có phải lỗi không?

19. Một hệ thống dùng key T&M và tự nhận revenue từ confirmation nội bộ trước AC. Có thể gọi nó đã đáp ứng DV-07 chỉ vì loại hợp đồng là theo giờ không? Nêu bằng chứng và phương án khi hệ thống thiếu khả năng đáp ứng.

20. Một báo cáo tháng 7 lấy tổng INV-10 12,6 + INV-20 8 − CM 0,5 = 20,1 triệu làm revenue, đồng thời bỏ REV-06. Hãy nêu sai lệch theo tháng, tác động tới margin và cách sửa ở định nghĩa/sự kiện.

## 17. Đáp án và cách tự đối chiếu

1. Giờ thực làm là lượng lao động đã thực hiện; giờ duyệt là phần đạt bước duyệt nội bộ; giờ nghiệm thu là phần khách xác nhận theo hợp đồng. Cuối tháng 6 lần lượt 20, 17 và 12 giờ. Không dùng ba số thay nhau trong cùng chỉ tiêu.

2. Toàn WBS-20 bị hoãn nghiệm thu tại AC-06, nên 5 giờ duyệt chưa đạt điều kiện doanh thu. Ba giờ bị trả về vẫn là giờ đã thực làm của TS-20, nên chi phí đã phát sinh tháng 6 theo quy ước không vốn hóa.

3. WBS-10: lao động 12 × 0,4 = 4,8 triệu; chi hộ 0,6; tổng 5,4. WBS-20: lao động 8 × 0,4 = 3,2; nội bộ 0,4; tổng 3,6. Toàn dự án lao động 8, ngoài lao động 1, tổng 9 triệu VND.

4. Revenue tháng 6 là 12 × 1 triệu + 0,6 triệu = 12,6 triệu. Invoice 0, AR 0, khoản đã nghiệm thu chưa invoice 12,6 triệu. AC-06 và REV-06/10 đúng ngày, cùng lịch INV-10 chỉ có vào 02/07, là căn cứ chênh kỳ hợp lệ.

5. Nợ AR KH-07/Có khoản đã nghiệm thu chưa hóa đơn 12,6 triệu. Revenue mới từ INV-10 là 0; revenue đã ở tháng 6. Không Có revenue thêm trong cùng phương pháp trực tiếp.

6. Cần Nợ doanh thu billing/Có khoản chưa hóa đơn 12,6 triệu để bù dòng Có revenue của invoice chuẩn. Toàn chuỗi ròng chỉ chuyển chưa hóa đơn sang AR. Không ghi thêm chuyển trực tiếp, vì sẽ chuyển khoản này hai lần.

7. Tổng thực làm vẫn 20 giờ; chi phí mới từ TS-20R bằng 0. Ba giờ là phần cũ của TS-20 được duyệt lại, đề bài nêu không thêm giờ hoặc chi phí. Chi phí 1,2 triệu của ba giờ đó đã nằm trong tháng 6.

8. Revenue trước giảm từ AC-07 là 8 triệu; INV-20 là 8 triệu. Invoice cùng ngày chuyển khoản tương ứng sang AR, không tạo thêm revenue lần hai. Trong mô hình ròng có thể là Nợ AR/Có revenue 8 triệu với đủ hai tham chiếu.

9. INV-10 nhận 12,6 triệu và hết; INV-20 nhận 6 triệu, còn 2 triệu. Tranh chấp chưa có thỏa thuận giảm không tự đảo AC-07 hoặc giảm revenue theo ca.

10. Revenue WBS-20 và invoice thuần INV-20 đều là 8 − 0,5 = 7,5 triệu. AR còn 8 − 6 − 0,5 = 1,5 triệu. Không giảm thêm vì dữ kiện chỉ chấp thuận 0,5 triệu; phần 1,5 vẫn là phải thu.

11. Tháng 6: revenue 12,6; invoice 0; cash 0; cost 9; gross profit 3,6; AR 0; chưa invoice 12,6 triệu. Tháng 7: revenue 7,5; invoice thuần 20,1; cash 18,6; cost 0; gross profit 7,5; AR 1,5; chưa invoice 0.

12. PS-07: revenue 20,1; cost 9; margin 11,1 triệu. WBS-10: 12,6; 5,4; 7,2. WBS-20: 7,5; 3,6; 3,9. Margin tháng 7 riêng WBS-20 là 7,5 vì chi phí 3,6 đã ghi tháng 6; toàn WBS lấy đủ cả hai kỳ.

13. Tháng 6: 0 + 12,6 − 0 = 12,6. Tháng 7: 20,1 + 0 − 12,6 = 7,5 triệu. Công thức dùng cho ca không có advance billing/contract liability hoặc điều chỉnh khác chưa đưa vào; khi có chúng phải bổ sung thành phần và định nghĩa.

14. Đây là số dư tại hai mốc, không phải hai phát sinh. Toàn dự án đến cuối tháng 7 lấy số dư cuối 0. Doanh thu, billing, chi phí và cash mới là các phát sinh được cộng qua các kỳ không chồng lấn.

15. Tiền công trước giảm: theo giờ 20 triệu, theo mốc 12 + 8 = 20 triệu, trọn gói 19 triệu. Thêm chi hộ 0,6 riêng, tổng lần lượt 20,6; 20,6; 19,6 triệu. Chưa đủ quy tắc phân bổ trọn gói 19 theo WBS/kỳ để tự tạo đáp án recognition cho phương án đó.

16. Không cộng. Hai số là trạng thái revenue tháng 6 tại hai lần quan sát. OK-2 nạp INV-10/10, chuyển chưa invoice sang AR và revenue mới của dòng invoice bằng 0.

17. Không chỉ là lệch kỳ. Bản lỗi thiếu REV-06/10 dù nguồn đã ghi theo AC-06. Kiểm tra đúng khóa PS-07/WBS-10/năm 2026/REV-06/10 và INV-10/10, đồng thời revenue mới của INV phải bằng 0.

18. Giữ amount 12.600.000 và posting date 30/06; ngày nạp bù là 03/07 được lưu riêng. FIX-2 new row 0 là đúng nếu khóa đã tồn tại và khớp từ FIX-1, revenue tháng 6 vẫn 12,6 triệu. ERR-1 new row 0 thì khóa thiếu nên là lỗi khác.

19. Không. Phải chứng minh 5 giờ duyệt WBS-20 chưa tạo revenue trước nghiệm thu và AC-06/AC-07 được xử lý đúng. Nếu scope/key không đáp ứng, ghi giới hạn, đánh giá giải pháp phù hợp hoặc dùng sổ sự kiện mô phỏng có kiểm soát; không đổi quy tắc DV-07 hay gọi mô phỏng là automation SAP đã cấu hình.

20. Báo cáo đang dùng invoice thuần thay recognition. Tháng 6 bị thiếu revenue 12,6, lãi gộp sẽ thành −9 nếu vẫn giữ cost đúng; tháng 7 revenue bị cao 12,6 so với đúng 7,5. Tổng revenue dự án có thể vẫn 20,1 nên tổng đúng che sai kỳ. Sửa bằng recognition theo AC/REV đúng kỳ và INV-10 revenue mới ròng 0, giữ đầy đủ invoice/cash/CM trong chỉ tiêu riêng.

## 18. Các điểm cần nêu khi giải thích với người sử dụng

Thay vì nói chung “doanh thu không khớp hóa đơn”, hãy nêu sự kiện và khoảng thời gian. Với DV-07: AC-06 làm phát sinh 12,6 triệu doanh thu tháng 6; INV-10 tháng 7 chuyển khoản đó thành phải thu. Khoản chênh có chứng từ, giá trị và cơ chế kết chuyển rõ ràng.

Nếu nguồn đã có REV-06 nhưng đích thiếu, đó là lỗi tính đầy đủ dữ liệu cần được xử lý trước phát hành báo cáo. Invoice đã đến không thay được sự kiện revenue. Phải kiểm tra cả khóa, tác động và ngày, không chỉ tổng tiền.

Khi người dùng hỏi vì sao tháng 7 lãi cao dù không có giờ làm mới, giải thích chi phí đã được ghi tháng phát sinh. Khi hỏi vì sao còn phải thu dù dự án đã nghiệm thu, giải thích PAY-07 và CM-07 chỉ giảm nghĩa vụ về 1,5 triệu, chưa xóa hết.

Kết quả đúng phải đồng thời giữ được câu chuyện nghiệp vụ, số liệu theo kỳ và tham chiếu giải pháp. Một báo cáo chỉ có tổng dự án đúng vẫn có thể sai doanh thu tháng, margin WBS hoặc tính đầy đủ của dữ liệu.

## 19. Tài liệu tham khảo và phạm vi sử dụng

Nguồn SAP hỗ trợ đối chiếu khả năng giải pháp và cách theo dõi. Quy tắc DV-07 lấy từ ngữ cảnh bài tập đã được cung cấp, không được suy thành chính sách mặc định của các sản phẩm trong danh sách.

1. [SAP Help — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html): phân biệt billing với bước post và journal entry.
2. [SAP Help — Dynamic Items](https://help.sap.com/docs/SAP_ERP/b4174aff4a234ed5be928a10c60997fb/1ac8df533fbf424de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.latest): cơ chế tổng hợp tài nguyên theo DIP trong phạm vi PS/CS.
3. [SAP Learning — Explaining Revenue Recognition Methods](https://learning.sap.com/courses/exploring-sales-intercompany-processes-in-sap-s-4hana-cloud-public-edition-professional-services/explaining-revenue-recognition-methods_c6dca6c7-0ef8-4eec-b07e-4844136a08e0): phương pháp/key theo loại dự án Professional Services.
4. [SAP Learning — Introducing SAP Revenue Accounting and Reporting](https://learning.sap.com/courses/integrating-revenue-accounting-and-reporting-with-sap-brim/introducing-sap-revenue-accounting-and-reporting): vai trò contract, POB, fulfillment, invoice và posting.
5. [SAP Help — Universal Revenue Recognition for Customer Projects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/ff5d981154a1486ea554686564dfe32b.html?locale=en-US): phạm vi kết hợp EBRR và Contract-Based Revenue Recognition.
6. [SAP Help — Event-Based Revenue Recognition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/7fd9ad1108b94403a2871cf348d4b891.html?locale=en-US): sự kiện, adjustment và yêu cầu closing theo scope.
7. [SAP Help — Invoicing in Revenue Accounting and Reporting](https://help.sap.com/docs/SAP_REVENUE_ACCOUNTING_AND_REPORTING/fbe7271a976e48f0ba475bc569c4d77f/8e7cc453b767aa23e10000000a441470.html): planned invoice và invoiced amount trong phạm vi RAR.
8. [SAP Help — Event-Based Revenue Recognition - Projects](https://help.sap.com/docs/SAP_S4HANA_CLOUD/89d896ca9cd64318b1667df5ec00e4b2/4279c0edb8934bd3880e81679bcb2dc6.html): phân tích giá trị recognition dự án.
9. [SAP Help — Verification and Explanations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/cbc1b43d78464e48ad8b14e0887ba1e0.html?locale=en-US&state=PRODUCTION&version=2023.latest): Revenue Schedule và Revenue Explanation trong RAR.
10. [SAP Help — Integrating Credit/Debit Memos into Revenue Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/324d628a8043403ab3ba28137c4b6b48.html): điều chỉnh giá trong các scenario tích hợp được hỗ trợ.
