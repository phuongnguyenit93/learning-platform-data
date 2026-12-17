# Kiểm chứng thực hiện tại hiện trường, xác nhận thời gian vật tư và billing cho dịch vụ giá cố định hoặc theo tiêu hao

## 1. Mục tiêu và phạm vi nghiệp vụ

Trong SAP Functional, kiểm chứng dịch vụ tại hiện trường là quá trình đối chiếu **công việc thực sự đã làm**, **thời gian kỹ thuật viên**, **vật tư thực sự sử dụng**, **điều khoản thương mại** và **chứng từ kế toán** trước khi chốt dịch vụ và lập hóa đơn. Quy trình này kết nối quản lý khách hàng, vận hành dịch vụ, kho, mua hàng, kiểm soát chi phí, bán hàng và tài chính. Một lệnh dịch vụ có thể hoàn tất về mặt kỹ thuật nhưng vẫn chưa đủ điều kiện xuất hóa đơn hoặc chưa ghi nhận đầy đủ chi phí.

Sau bài học, người học có thể:

1. Kiểm tra bằng chứng hoàn thành công việc tại địa điểm khách hàng, xác định khoản thời gian và vật tư nào hợp lệ.
2. Phân biệt **giá cố định (fixed price)** và **tính theo thời gian/vật tư tiêu hao (time and material, T&M)** để tránh tính thiếu, tính trùng hoặc thu sai thỏa thuận.
3. Lần theo quan hệ giữa lệnh dịch vụ, xác nhận thực hiện, xuất kho, yêu cầu lập hóa đơn, hóa đơn và bút toán FI/CO để xác định điểm sai lệch.
4. Thiết kế ca kiểm thử và tiêu chí nghiệm thu cho cấu hình SAP, kể cả trường hợp ngoại lệ, hoàn trả và điều chỉnh sau khi đã lập hóa đơn.

**Phạm vi áp dụng:** Bài sử dụng mô hình khái niệm của SAP S/4HANA Service với *service order* và *service confirmation*. Doanh nghiệp có thể tích hợp SAP Field Service Management (FSM) để điều phối kỹ thuật viên và thu thập dữ liệu hiện trường. Với SAP ECC hoặc quy trình Customer Service (CS)/Plant Maintenance (PM) truyền thống, bước tập hợp chi phí và tính phí có thể dùng *resource-related billing*, *dynamic item processor (DIP)* hoặc billing plan. Tên ứng dụng, trạng thái, loại item và thời điểm phát sinh chứng từ phụ thuộc phiên bản, phạm vi triển khai và customizing; không giả định một màn hình hay mã giao dịch áp dụng cho mọi hệ thống.

## 2. Nhận diện dữ liệu và chứng từ nguồn

| Đối tượng | Nội dung cần kiểm tra | Vai trò trong đối soát |
| --- | --- | --- |
| Hợp đồng/báo giá dịch vụ | Khách hàng, thiết bị, phạm vi, SLA, bảng giá, loại tính phí, điều khoản nghiệm thu, các khoản ngoài phạm vi | Xác định **được phép thu khoản nào**, khi nào thu |
| Service order và item | Mã lệnh, item, service product, phần việc, số lượng kế hoạch, giá dự kiến, người chịu trách nhiệm | Định danh công việc và căn cứ điều phối |
| Phân công/phiếu công tác hiện trường | Kỹ thuật viên, lịch hẹn, địa điểm, thiết bị/serial, thời điểm thực hiện, bằng chứng khách hàng | Xác minh công việc thực sự diễn ra |
| Service confirmation và dòng xác nhận | Thời gian, hoạt động, số lượng, vật tư, người xác nhận, trạng thái, chỉ báo tính phí | Ghi nhận **số lượng thực tế được xác nhận**; không đồng nghĩa tất cả đều tính phí |
| Chứng từ kho/vật tư | Mã hàng, số lượng, đơn vị, kho, lô/serial, goods issue/return và tham chiếu lệnh | Chứng minh biến động tồn kho và chi phí vật tư |
| Chi phí thực tế FI/CO | Chi phí nhân công, vật tư, bên thứ ba, đối tượng tập hợp chi phí, kỳ ghi sổ | Đo chi phí thực hiện và lợi nhuận |
| Billing document request / nguồn billing | Dòng đủ điều kiện thu, số lượng/giá trị tính phí, tham chiếu order/confirmation | Cầu nối từ nghiệp vụ dịch vụ sang hóa đơn, nếu giải pháp dùng bước này |
| Billing document và chứng từ FI | Khách hàng, dòng hóa đơn, điều kiện giá, thuế, tổng tiền, trạng thái hạch toán | Chứng minh giá trị đã lập hóa đơn và đã ghi nhận sổ cái |

Giữ được **chuỗi khóa tham chiếu** là yêu cầu quan trọng: service order + item → confirmation + dòng → material document (nếu có) → nguồn billing + dòng → invoice + dòng → accounting document. Không đối soát chỉ dựa vào cùng ngày, cùng khách hàng hoặc cùng số tiền, vì một khách hàng có thể có nhiều lần sửa chữa và một lệnh có thể được xác nhận hay lập hóa đơn nhiều đợt.

Ba đại lượng cần phân biệt ở mọi bước:

- **Planned:** thời gian, số lượng và giá trị dự kiến khi lập kế hoạch.
- **Actual/confirmed:** thời gian và vật tư đã thực hiện, được xác nhận và có bằng chứng.
- **Billable/invoiced:** phần thực tế được phép thu theo điều khoản, rồi phần đã thực sự lên hóa đơn. Có trường hợp chi phí đã phát sinh nhưng số tiền được thu bằng 0, như bảo hành hoặc khuyến mại.

## 3. Luồng xử lý từ hiện trường đến kế toán

~~~mermaid
flowchart TD
    A["Kiểm tra hợp đồng, khách hàng, thiết bị và service order"] --> B["Điều phối kỹ thuật viên / công việc hiện trường"]
    B --> C["Ghi thời gian, hoạt động, vật tư và bằng chứng"]
    C --> D["Rà soát và phê duyệt service confirmation"]
    D --> E["Đối chiếu xuất/hoàn kho, công lao động, chi phí thực tế"]
    E --> F{"Điều khoản tính phí?"}
    F -->|"Giá cố định"| G["Kiểm tra giá đã chốt và điều kiện mốc nghiệm thu"]
    F -->|"Theo tiêu hao"| H["Chọn dòng actual hợp lệ và áp bảng giá T&M"]
    G --> I["Release for billing / tạo nguồn billing phù hợp"]
    H --> I
    I --> J["Lập và kiểm tra hóa đơn"]
    J --> K["Kiểm tra FI/CO, đối chiếu công nợ và khóa hồ sơ"]
~~~

Trên thực tế, ghi nhận xuất kho và chi phí có thể diễn ra trước, trong hoặc sau bước service confirmation, tùy cấu hình tích hợp. **Thời điểm hoàn thành kỹ thuật, thời điểm ghi chi phí và thời điểm lập hóa đơn là ba mốc khác nhau.** Vì thế cần đối chiếu cả trạng thái và chứng từ, thay vì chỉ xem lệnh đã chuyển sang “Completed”.

### Các cổng kiểm soát

| Cổng | Điều kiện tối thiểu trước khi đi tiếp | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Trước khi ra hiện trường | Lệnh hợp lệ; xác định đúng khách hàng, thiết bị, bảo hành/hợp đồng và mô hình giá | Lệnh thuộc bảo hành nhưng được cấu hình tính phí thông thường |
| Trước khi chấp nhận confirmation | Có bằng chứng thực hiện; thời gian, vật tư, người làm và lý do phát sinh được kiểm tra | Cùng kỹ thuật viên xác nhận chồng thời gian; sử dụng sai serial |
| Trước khi release billing | Xác định khoản được thu, người phê duyệt, mốc nghiệm thu và thay đổi ngoài phạm vi | Khoản vượt giá cố định chưa có change order được duyệt |
| Trước khi phát hành hóa đơn | Khách hàng nhận hóa đơn, đơn vị tiền, thuế, kỳ billing, giá và số lượng hợp lệ | Dòng bill bị lặp hoặc thiếu so với nguồn billing |
| Khi đóng hồ sơ | Hóa đơn/bút toán đúng trạng thái; hoàn trả/điều chỉnh được xử lý; có truy vết | Đã lập hóa đơn nhưng lệnh còn xác nhận chờ duyệt hoặc chi phí chưa lên sổ |

Các điều kiện trên là thiết kế kiểm soát nghiệp vụ nên được cấu hình hoặc kiểm tra trong quy trình phê duyệt. Chẳng hạn, chữ ký khách hàng chỉ là điều kiện chặn tự động nếu hệ thống thực sự có quy tắc xác nhận tương ứng; một tệp ảnh đính kèm đơn lẻ không tự tạo ra ràng buộc trong SAP.

## 4. Kiểm chứng dữ liệu thực hiện tại hiện trường

### 4.1. Xác minh công việc, người thực hiện và thời gian

Đối chiếu mã service order/item với lịch điều phối, địa điểm, thiết bị và mã định danh kỹ thuật viên. Một service order có thể chứa nhiều hạng mục và một hạng mục có thể cần nhiều lượt xác nhận. Thời gian làm việc phải gắn với hoạt động cụ thể, ngày thực hiện, múi giờ, đơn vị giờ/phút và thời điểm phê duyệt. Khi tính phí theo giờ, chính sách làm tròn, mức tính tối thiểu, thời gian di chuyển, nghỉ giải lao, làm ngoài giờ và bảo hành phải được xác định trước.

Ví dụ: kỹ thuật viên đến lúc 08:00, bắt đầu sửa chữa lúc 08:20, nghỉ 20 phút và kết thúc lúc 11:50. Nếu chính sách chỉ tính thời gian thao tác thực tế thì **3 giờ 10 phút** = 3,1667 giờ trước khi làm tròn; không tự lấy toàn bộ khoảng 08:00–11:50 làm 3 giờ 50 phút. Kiểm tra thêm quy tắc làm tròn áp dụng cho từng dòng hay tổng theo ca, vì hai cách có thể cho kết quả khác nhau. Nếu timesheet/CATS và service confirmation cùng được dùng, phải xác định nguồn nào hạch toán chi phí và nguồn nào làm căn cứ tính phí để tránh cộng đôi.

Các trường nên kiểm chứng gồm: mã nguồn dữ liệu (ứng dụng mobile/FSM hay SAP), mã lần đồng bộ, kỹ thuật viên, order/item, mã hoạt động, ngày giờ bắt đầu/kết thúc, thời lượng, đơn vị, người duyệt và trạng thái billable. Khi thiết bị mất mạng, bản ghi đồng bộ lại cần được nhận diện qua định danh nguồn ổn định; việc có hai dòng cùng số giờ không tự chứng minh hai lượt làm việc khác nhau.

### 4.2. Xác minh vật tư, phụ tùng

Đối với từng vật tư, xác định mã material, mô tả, đơn vị tính, số lượng đã mang đến, số lượng **lắp/tiêu hao**, số lượng hoàn lại, kho xuất, batch/serial nếu có và thiết bị nhận vật tư. Cần phân biệt:

- **Kế hoạch cấp phát:** dự kiến cần vật tư, chưa chứng minh đã dùng.
- **Goods issue:** chứng từ xuất kho/ghi giảm tồn và có thể ghi nhận chi phí; chưa chắc toàn bộ lượng xuất đã được lắp cho khách.
- **Service confirmation:** ghi số lượng đã sử dụng hoặc hoàn thành theo hoạt động; cần so với biến động kho nếu giải pháp quản lý hai luồng riêng.
- **Goods return/reversal:** đưa vật tư chưa dùng về kho hoặc đảo sai bút toán; có thể làm thay đổi chi phí, số lượng tính phí hoặc cả hai.

Ví dụ, kho xuất 4 bộ lọc, kỹ thuật viên lắp 3 và hoàn 1. Số tiêu hao ròng kỳ vọng là **3 bộ**. Nếu hệ thống vẫn ghi chi phí/billing của 4 bộ thì cần xem return đã được hạch toán, tham chiếu đúng lệnh và cập nhật đến nguồn billing hay chưa. Đơn vị đo (EA, BOX...), quy đổi, định giá tồn kho, lô và serial phải nhất quán.

Phụ tùng lấy từ tồn kho, mua trực tiếp cho lệnh dịch vụ hoặc do nhà thầu phụ cung cấp có thể phát sinh chứng từ khác nhau. Với mua trực tiếp, đối chiếu thêm đơn mua hàng, nhận hàng, hóa đơn nhà cung cấp và quy tắc phân bổ chi phí; không giả định mọi vật tư đều có một goods issue từ kho nội bộ.

### 4.3. Bằng chứng và phê duyệt

Hồ sơ hiện trường hữu ích gồm mô tả lỗi ban đầu, biện pháp xử lý, mã thiết bị/serial, hình ảnh trước/sau, kết quả thử máy, biên bản nghiệm thu, xác nhận của khách hàng và lý do từ chối/không tính phí. Các tài liệu này cần liên kết đúng order, thiết bị và thời điểm thực hiện. Với kết nối FSM, kiểm tra ánh xạ service call/appointment/activity ↔ SAP order/item/confirmation, trạng thái đồng bộ và lỗi tích hợp.

Phê duyệt nên tách rõ **đúng về kỹ thuật** (đã làm, đã dùng), **đúng về thương mại** (được phép thu) và **đúng về kế toán** (đã ghi nhận đúng đối tượng, kỳ và tài khoản). Một người duyệt kỹ thuật không mặc nhiên có quyền đổi bảng giá hoặc chấp thuận phát sinh ngoài hợp đồng.

## 5. Hai cơ chế billing và khác biệt cốt lõi

| Tiêu chí | Giá cố định (fixed price) | Theo tiêu hao (time and material, T&M) |
| --- | --- | --- |
| Căn cứ giá bán | Số tiền cố định/mốc thanh toán đã thỏa thuận | Giờ, vật tư, chi phí hoặc khoản phụ thu được duyệt × đơn giá/quy tắc pricing |
| Vai trò actual | Chứng minh hoàn thành; ghi chi phí; phân tích lãi/lỗ | Vừa chứng minh hoàn thành vừa là nguồn số lượng đề nghị tính phí |
| Tăng giờ/vật tư | Thường **không tự tăng** doanh thu hợp đồng | Có thể tăng doanh thu nếu nằm trong phạm vi được tính phí |
| Nghiệm thu | Theo điều kiện hoàn tất hoặc mốc billing trong hợp đồng | Theo dòng xác nhận, đợt thực hiện hoặc thỏa thuận thời điểm bill |
| Kiểm soát trọng yếu | Không lập hóa đơn quá giá/mốc; quản lý phát sinh ngoài phạm vi | Không bỏ sót, tính trùng hoặc tính cả dòng non-billable |
| Đối chiếu kết quả | Tổng invoice so với giá trị/mốc đã duyệt | Tổng invoice so với khối lượng actual hợp lệ và pricing |

**Fixed price** không có nghĩa là không cần confirmation hoặc bỏ qua vật tư. Xác nhận thực hiện vẫn cần để nghiệm thu, ghi chi phí, kiểm soát chất lượng và đo lợi nhuận. Nếu khách duyệt hạng mục phát sinh, cần tài liệu thay đổi phạm vi/giá và một cách thể hiện rõ trong service order, quotation, change order hoặc chứng từ phù hợp; không tự cộng tiền vào hóa đơn ban đầu.

**T&M** không có nghĩa mọi giờ có mặt và mọi vật tư đã xuất kho đều được thu. Chỉ những dòng có căn cứ hợp đồng, đã hoàn tất/duyệt, không bị loại trừ và không bị tính phí trước đó mới được đưa vào billing. Dòng chi phí nội bộ có thể hiện trong CO nhưng có chỉ báo non-billable ở phía thương mại.

Trong S/4HANA Service, nguồn billing có thể được tạo qua bước release for billing rồi xử lý ở quy trình billing; trong CS/PM truyền thống, nguồn tính phí có thể đến từ DIP/resource-related billing. Người cấu hình phải xác nhận kiến trúc thực tế trước khi chọn giao dịch kiểm thử hoặc viết tài liệu thao tác.

## 6. Ví dụ 1 — Dịch vụ giá cố định

**Tình huống minh họa (VND, chưa thuế):** Khách hàng ký bảo dưỡng trọn gói một máy công nghiệp với **giá bán cố định 8.000.000 VND** khi hoàn thành và nghiệm thu. Dự toán có 4 giờ công, chi phí nội bộ 350.000 VND/giờ và 2 phụ tùng, giá vốn 900.000 VND/chiếc. Kỹ thuật viên thực tế làm 5 giờ và dùng 3 phụ tùng. Giả định toàn bộ 5 giờ và 3 phụ tùng là chi phí hợp lệ, không có phụ phí được khách duyệt thêm.

| Chỉ tiêu | Kế hoạch | Thực tế đã xác minh |
| --- | ---: | ---: |
| Giờ kỹ thuật | 4 giờ | 5 giờ |
| Chi phí công lao động | 1.400.000 | 1.750.000 |
| Phụ tùng tiêu hao | 2 chiếc | 3 chiếc |
| Chi phí phụ tùng | 1.800.000 | 2.700.000 |
| **Tổng chi phí trực tiếp** | **3.200.000** | **4.450.000** |
| **Doanh thu hợp đồng trước thuế** | **8.000.000** | **8.000.000** |
| Lãi gộp trực tiếp (chưa phân bổ chi phí khác) | 4.800.000 | 3.550.000 |

Lãi gộp thực tế = 8.000.000 − 4.450.000 = **3.550.000 VND**; tỷ lệ lãi gộp trực tiếp = 3.550.000 / 8.000.000 = **44,375%**. Vì đây là hợp đồng giá cố định, **hóa đơn theo giá trị hợp đồng vẫn là 8.000.000 VND trước thuế** khi đã đạt điều kiện lập hóa đơn. Một giờ và một phụ tùng vượt dự toán làm giảm lợi nhuận; chúng không mặc nhiên tạo thêm doanh thu.

**Đường kiểm chứng:** (1) service order item có giá/mốc thu đúng 8.000.000; (2) confirmation ghi 5 giờ, 3 phụ tùng có người duyệt; (3) kho và CO phản ánh 3 phụ tùng thực dùng và chi phí công theo quy tắc hạch toán; (4) nghiệm thu đạt yêu cầu; (5) nguồn billing và invoice không vượt phần hợp đồng đến hạn; (6) FI ghi nhận doanh thu, thuế và công nợ đúng quy tắc hệ thống. Thuế thực tế được xác định theo mã thuế, thời điểm và quy định áp dụng, không suy ra từ các số ví dụ trước thuế.

Nếu khách chấp thuận thêm một hạng mục giá 1.200.000 VND, đây là **phát sinh thương mại có phê duyệt riêng**. Chỉ sau khi cập nhật phạm vi/giá và quy trình billing phù hợp mới kiểm tra khoản thu bổ sung; không sửa confirmation để giả lập giá bán.

## 7. Ví dụ 2 — Dịch vụ tính theo thời gian và vật tư

**Tình huống minh họa độc lập (VND, chưa thuế):** Một dịch vụ sửa máy theo T&M đã được khách hàng đồng ý đơn giá công 650.000 VND/giờ, phụ tùng bán 1.200.000 VND/chiếc và phí đi lại một lần 300.000 VND nếu được chấp thuận. Sau nghiệm thu, có 3,5 giờ công billable, 2 phụ tùng thực lắp và 1 khoản đi lại được duyệt.

| Dòng billing hợp lệ | Khối lượng × đơn giá | Thành tiền trước thuế |
| --- | --- | ---: |
| Công sửa chữa | 3,5 giờ × 650.000 | 2.275.000 |
| Phụ tùng | 2 chiếc × 1.200.000 | 2.400.000 |
| Phí đi lại | 1 lần × 300.000 | 300.000 |
| **Tổng dự kiến lập hóa đơn** | | **4.975.000** |

Giả sử chi phí nội bộ công là 300.000 VND/giờ, giá vốn phụ tùng 700.000 VND/chiếc và chi phí đi lại thực tế 180.000 VND. Tổng chi phí = 3,5 × 300.000 + 2 × 700.000 + 180.000 = **2.630.000 VND**. Lãi gộp trực tiếp = 4.975.000 − 2.630.000 = **2.345.000 VND**, tương đương khoảng **47,14%** doanh thu trước thuế.

Nếu kỹ thuật viên còn ghi 0,5 giờ sửa lỗi do chính doanh nghiệp gây ra và dòng này bị đánh dấu **non-billable**, 0,5 giờ có thể vẫn là chi phí nội bộ nhưng không được cộng 325.000 VND vào số tiền khách phải trả. Nếu phụ tùng được xuất 3 chiếc, chỉ lắp 2 và hoàn kho 1 thì nguồn billing phải xác định đúng **2 chiếc billable**, đồng thời kiểm tra return đã được ghi nhận.

**Đường kiểm chứng:** confirmation hợp lệ → chính sách billable → đơn giá/điều kiện pricing có hiệu lực → nguồn billing → dòng invoice → bút toán FI. Nên kiểm tra riêng đơn vị giờ, cách làm tròn, chiết khấu, giá đặc biệt theo khách hàng, khoản giới hạn chi phí (*cap*) và khoản đặt cọc/tạm ứng nếu hợp đồng có quy định.

## 8. Phương pháp đối soát xuyên phân hệ

Để xác định nguyên nhân sai lệch, đi theo từng **dòng công việc**, không chỉ lấy tổng tiền cả lệnh. Bảng dưới đây gợi ý các phép đối chiếu:

| Mối đối chiếu | Câu hỏi kiểm tra | Sai lệch mẫu và hướng tìm |
| --- | --- | --- |
| Hợp đồng ↔ order | Mô hình giá, bảo hành, khách hàng thanh toán và mốc nghiệm thu có được mang sang đúng không? | Lệnh T&M bị gán fixed price → kiểm tra item/pricing setup và nguồn tham chiếu |
| Order ↔ confirmation | Dòng thực tế có tham chiếu đúng order/item, người thực hiện và công việc không? | 2 confirmation cùng mã lần đồng bộ → kiểm tra trùng tích hợp |
| Confirmation ↔ timesheet/CO | Giờ công được duyệt đã phản ánh chi phí đúng đối tượng và không ghi hai lần? | Chi phí công cao gấp đôi → rà soát nguồn hạch toán và reposting |
| Confirmation ↔ kho | Số lượng dùng ròng = đã xuất − đã hoàn, sau khi tính các luồng mua trực tiếp? | Xuất 4, dùng 3, hoàn 1 nhưng billing 4 → kiểm tra return và billable quantity |
| Actual ↔ billing source | Dòng nào billable, bị loại, đã bill trước hoặc chờ nghiệm thu? | 3,5 giờ được duyệt nhưng chỉ chuyển 3 giờ → xem rounding, pricing unit, trạng thái release |
| Billing source ↔ invoice | Mỗi dòng được thu đúng một lần, đúng giá, thuế, đơn vị tiền và thời điểm? | Một confirmation lên 2 invoice không phải credit/rebill → kiểm tra lịch sử sử dụng nguồn billing |
| Invoice ↔ FI-AR/GL/CO | Hóa đơn đã hạch toán, công nợ/doanh thu/thuế đúng và chi phí cùng kỳ có được nhận diện? | Có billing document nhưng không có bút toán FI hợp lệ → xem lỗi posting, hủy hoặc trạng thái chuyển sổ |

Với T&M, số tiền kiểm tra trước thuế về nguyên tắc là tổng các **dòng billable được chấp thuận × đơn giá phù hợp**, sau chiết khấu/phụ phí theo pricing, trừ phần đã lập hóa đơn hoặc đã điều chỉnh. Không dùng phép nhân đơn giản này thay cho pricing engine khi có thang giá, mức tối thiểu, bậc giá hay làm tròn theo quy tắc.

Với fixed price, kiểm tra **giá trị hợp đồng/mốc đến hạn − giá trị đã lập hóa đơn ròng**; khối lượng thực tế được đối chiếu ở tuyến nghiệm thu và chi phí. Không lấy số giờ thực tế × bảng giá giờ để “sửa” doanh thu hợp đồng giá cố định.

### Mẫu sổ đối chiếu một dòng

| Trường | Ví dụ minh họa | Ý nghĩa kiểm tra |
| --- | --- | --- |
| Order / item | SO-DEMO-01 / 10 | Khóa nghiệp vụ gốc |
| Confirmation / line | SC-DEMO-02 / 20 | Bản ghi actual được duyệt |
| Loại và số lượng | Labor / 3,5 h | Khối lượng thực tế |
| Billable quantity | 3,5 h | Khối lượng được phép thu |
| Pricing reference | 650.000 VND/h | Điều kiện giá cần đối soát |
| Expected amount | 2.275.000 VND | Kết quả kiểm chứng trước thuế |
| Billing source / invoice line | Điền ID thực tế | Chứng minh đã chuyển và đã bill |
| Material/FI/CO evidence | Điền ID thực tế | Chứng minh chi phí, tồn kho, hạch toán |
| Kết luận | Match / thiếu / trùng / chờ duyệt | Quyết định xử lý và người phụ trách |

Các mã “DEMO” chỉ là nhãn của tình huống học tập, không phải số chứng từ thật hay mã giao dịch SAP. Trong môi trường thực tế, lấy số chứng từ và kỳ kế toán trực tiếp từ hệ thống, theo dõi cả các tham chiếu hủy, đảo hoặc credit memo.

## 9. Phân tích lỗi thường gặp

| Hiện tượng | Giả thuyết nghiệp vụ/cấu hình | Bước xác minh và xử lý |
| --- | --- | --- |
| Lệnh hoàn thành nhưng chưa xuất hóa đơn | Chưa release for billing; chưa đạt mốc; thiếu nghiệm thu; bill block; khách hàng thanh toán thiếu dữ liệu | Xem trạng thái item, approval, billing due/source và thông báo lỗi; chỉ gỡ chặn khi đủ điều kiện |
| T&M lập hóa đơn thiếu giờ công | Confirmation chưa duyệt; dòng non-billable; sai đơn vị, quy tắc làm tròn hoặc nguồn xác nhận | So từng dòng và nguồn hạch toán; sửa dữ liệu nguồn/điều kiện được duyệt rồi tái xử lý |
| T&M tính phí vật tư chưa dùng | Xuất kho bị hiểu là tiêu hao; return chưa ghi; ánh xạ item sai | Kiểm tra goods issue, return và actual lắp đặt; chỉnh chứng từ kho và billing theo quy trình |
| Fixed price tăng tiền vì phát sinh vật tư | Áp logic resource-related billing không phù hợp cho item giá cố định | Kiểm tra item category, pricing và cách tạo nguồn billing; chỉ bill phát sinh qua thay đổi hợp đồng được duyệt |
| Doanh thu đúng nhưng biên lợi nhuận sai | Giá vốn sai, sai cost center/object, thiếu chi phí nhân công hoặc chi phí nhà thầu | Truy CO, vật tư, labor cost rate, bút toán phân bổ và kỳ ghi sổ |
| Một lần làm việc xuất hiện hai confirmation | Đồng bộ FSM/mobile lặp, retry không có nhận diện idempotency | Đối chiếu external ID, timestamp, thứ tự version và liên kết order; xử lý bản ghi trùng theo kiểm soát dữ liệu |
| Hủy/đổi invoice nhưng báo cáo vẫn ghi đủ doanh thu | Chưa cập nhật chứng từ hủy/credit; chênh kỳ; báo cáo lấy hóa đơn gốc thay vì số ròng | Theo dõi tài liệu tham chiếu, trạng thái hạch toán, credit memo và số dư FI |
| Giá bán trên hóa đơn không đúng hợp đồng | Condition/pricing date sai; tiền tệ, đơn vị giá, chiết khấu, tax classification khác | So nguồn hợp đồng, pricing procedure/condition và ngày hiệu lực; hiệu chỉnh có phê duyệt |

Khi tìm lỗi, ưu tiên xác định **bản ghi gốc sai** và chứng từ nào đã phát sinh từ đó. Không sửa tay hóa đơn hoặc bút toán để “khớp tổng” nếu dữ liệu nguồn còn sai; thay vào đó thực hiện quy trình điều chỉnh, hủy/đảo và tái lập chứng từ được phép trong hệ thống, giữ nguyên dấu vết kiểm toán.

## 10. Bộ ca kiểm thử nghiệp vụ/UAT

Chạy các ca trong môi trường kiểm thử với khách hàng, service product, kho, cost rate và pricing condition được chuẩn bị có chủ đích. Với mỗi ca, lưu order ID, confirmation ID, chứng từ kho, nguồn billing, invoice, bút toán FI/CO và kết quả thực tế. Các tên trạng thái trong tiêu chí dưới đây là **ý nghĩa nghiệp vụ**, không bắt buộc trùng nhãn status của một phiên bản SAP cụ thể.

| Ca | Thao tác/điều kiện | Kết quả đạt |
| --- | --- | --- |
| UAT-01 | Fixed price 8.000.000, thực tế vượt dự toán giờ và vật tư, đã nghiệm thu | Invoice trước thuế đúng 8.000.000; actual cost đủ; không tự tăng doanh thu |
| UAT-02 | Fixed price chưa đủ mốc nghiệm thu/billing | Dòng chưa đủ điều kiện không được đưa vào invoice; lý do chặn truy vết được |
| UAT-03 | T&M xác nhận 3,5 giờ + 2 phụ tùng + 1 phí đi lại được duyệt | Tổng trước thuế 4.975.000, đúng từng dòng, một lần ghi nguồn |
| UAT-04 | Thêm 0,5 giờ non-billable có chi phí | Chi phí hiện đúng theo cấu hình; doanh thu không tăng vì 0,5 giờ |
| UAT-05 | Xuất 4, dùng 3, hoàn 1 | Kho/chi phí ròng đúng 3; T&M chỉ bill phần được duyệt; fixed price không thay giá |
| UAT-06 | Gửi lại cùng bản ghi từ FSM/mobile | Không phát sinh confirmation hoặc billing trùng ngoài quy tắc xử lý phiên bản được thiết kế |
| UAT-07 | Điều chỉnh giờ hoặc vật tư sau khi invoice đã phát hành | Có quy trình bổ sung/credit/rebill được phê duyệt; số tiền ròng và FI khớp, giữ được lịch sử |
| UAT-08 | Hạng mục bảo hành/non-billable, vẫn dùng công và phụ tùng | Actual và chi phí có thể ghi; hóa đơn khách đúng 0 đối với phần miễn phí, nếu điều khoản quy định |
| UAT-09 | Khác đơn vị tính, mức làm tròn, đơn giá hiệu lực hoặc tiền tệ | Pricing đúng điều kiện hợp đồng và dữ liệu master; không tự quy đổi ngoài quy tắc |
| UAT-10 | Lỗi posting FI hoặc thiếu dữ liệu thuế/khách hàng | Có lỗi/trạng thái rõ ràng; không coi “billed” và “posted” là tương đương khi chứng từ kế toán chưa hợp lệ |

**Tiêu chí nghiệm thu đối soát:** có thể truy từ hóa đơn về dòng nguồn và chứng từ thực hiện; mỗi lượng billable chỉ được tính trong phạm vi cho phép; số lượng xuất/hoàn kho và chi phí phù hợp; tổng số tiền trước thuế khớp cơ chế giá; chứng từ điều chỉnh có liên kết; sai lệch được giải thích và có người phê duyệt.

## 11. Checklist đóng hồ sơ dịch vụ

- [ ] Xác định đúng khách hàng, thiết bị/serial, service order/item và phạm vi hợp đồng.
- [ ] Kiểm tra từng dòng confirmation: người thực hiện, thời điểm, hoạt động, số lượng, trạng thái duyệt và bằng chứng hiện trường.
- [ ] Đối chiếu vật tư dùng ròng với xuất/hoàn kho hoặc chứng từ mua trực tiếp; kiểm tra batch/serial, đơn vị tính và nơi tập hợp chi phí.
- [ ] Tách actual, cost và billable; ghi lý do cho dòng miễn phí, bảo hành, bị loại hoặc chờ khách duyệt.
- [ ] Với fixed price, xác minh giá/mốc đến hạn và mọi phát sinh được duyệt riêng. Với T&M, xác minh từng số lượng được thu, đơn giá và quy tắc pricing.
- [ ] Kiểm tra nguồn billing, số hóa đơn, số tiền trước thuế, mã thuế, công nợ và trạng thái posting.
- [ ] Đối chiếu lãi gộp dự kiến/thực tế, khoản còn chờ billing, hóa đơn điều chỉnh và các sai lệch chưa xử lý.
- [ ] Lưu khóa tham chiếu và bằng chứng để bộ phận dịch vụ, kho, kiểm soát chi phí và tài chính cùng truy xuất.

**Nguyên tắc cuối:** chứng cứ hoàn thành công việc trả lời “đã làm gì”; dữ liệu vật tư và FI/CO trả lời “đã tốn gì”; hợp đồng cùng trạng thái billable trả lời “được thu gì”; hóa đơn và bút toán trả lời “đã thu/ghi nhận gì”. Chỉ khi đối chiếu được cả bốn góc nhìn mới có thể khẳng định một dịch vụ hiện trường đã được kiểm chứng trọn vẹn.
