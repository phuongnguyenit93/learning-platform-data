# Phân biệt reposting, distribution, assessment và settlement theo mục đích

## 1. Bài toán: cùng chuyển chi phí nhưng không cùng ý nghĩa

Một dòng chi phí cần chuyển từ nơi đang tập hợp sang một đối tượng khác chưa đủ để quyết định dùng phương pháp nào. Nếu hóa đơn đã gán nhầm cost center, đó có thể là một yêu cầu sửa account assignment. Nếu hóa đơn được chủ động tập trung ở một cost center tiện ích rồi phân bổ theo mức sử dụng, đó là một thiết kế allocation. Nếu chi phí được tích lũy trên một order để sau đó kết chuyển theo trách nhiệm hoặc sang tài sản, đó là một yêu cầu settlement.

Chọn sai phương pháp có thể cho tổng Nợ/Có cân nhưng vẫn sai trách nhiệm, mất chi tiết cần thiết ở receiver hoặc bỏ qua quy tắc vòng đời của order. Vì vậy, phải bắt đầu bằng **mục đích kinh doanh, loại đối tượng và cách receiver cần nhìn thấy chi phí**.

Bài thuộc chương **Kiểm soát chi phí** của **SAP_FUNCTIONAL**. Người học sẽ kiểm tra dữ liệu chủ, cấu hình và chứng từ để phân biệt bốn cơ chế trong dòng nghiệp vụ FI/CO và các đối tượng liên quan. Trọng tâm là chọn phương pháp có căn cứ và kiểm chứng kết quả, không chỉ ghi nhớ mã giao dịch.

Sau bài học, người học cần làm được các việc sau:

- Phân biệt sửa chi phí bằng reposting với phân bổ định kỳ và kết chuyển đối tượng.
- Giải thích vì sao distribution giữ tài khoản/cost element gốc, còn assessment dùng assessment account.
- Nhận diện vai trò của settlement rule, settlement profile và allocation structure.
- Phân biệt settlement nội bộ trong CO với settlement ra tài sản hoặc receiver ngoài CO.
- Tính giá trị sender, receiver và phần còn lại trong những ca có dữ kiện rõ.
- Theo dõi dòng nguồn, dòng chuyển và phạm vi báo cáo để tránh đếm chi phí hai lần.
- Xác định khi nào cần sửa tại ứng dụng nguồn thay vì dùng một giao dịch CO để che lỗi.

Các tình huống trong bài là **dữ liệu giả định phục vụ học tập**, không dùng mã hay số dư của một bài khác. Các ca được đánh dấu độc lập; không cộng gộp số tiền giữa chúng. Không có bộ dữ liệu thực hành riêng được giao kèm bài này. Số tài khoản minh họa không đại diện hệ thống tài khoản pháp định hoặc danh mục chuẩn bắt buộc của SAP.

## 2. Ngôn ngữ chung trước khi so sánh

### 2.1. Sender, receiver và hai loại “distribution rule”

**Sender** là đối tượng đang mang giá trị được chuyển. **Receiver** là đối tượng nhận giá trị theo nghiệp vụ. Cần đọc loại đối tượng thực tế: cost center, internal order, WBS, asset, material hoặc profitability segment phù hợp với chức năng đã triển khai. Không phải mọi ứng dụng đều hỗ trợ cùng tập loại đối tượng.

Trong bài, **distribution** chỉ phương pháp phân bổ chi phí giữ cost element gốc trong phạm vi CO kinh điển được mô tả. Còn **distribution rule trong settlement rule** là dòng quy định receiver, tỷ lệ, kiểu settlement và các điều kiện liên quan. Hai cách dùng từ này không có nghĩa settlement đang chạy một distribution cycle.

Ví dụ: order ORD-ST64 có settlement rule chuyển 40% sang cost center và 60% sang WBS. Các dòng phần trăm là distribution rules của settlement. Không vì có từ distribution mà kết luận kết quả sẽ giữ original cost elements như một distribution cycle.

### 2.2. Chi phí ban đầu và chi phí nội bộ

Chi phí ban đầu có thể phát sinh từ hóa đơn mua hàng, xuất vật tư, lương hoặc quy trình nguồn khác. Chi phí nội bộ thể hiện luồng dịch vụ hay giá trị giữa các đối tượng quản trị. Một sender có thể mang cả hai, nhưng từng phương pháp không nhất thiết lấy được mọi loại giá trị.

Trong mô hình cost center accounting kinh điển của SAP, periodic reposting và distribution xử lý primary costs với original cost elements; assessment có thể phân bổ primary và secondary costs qua assessment cost element. Đây là khác biệt cần kiểm tra trước khi chọn nguồn. [SAP CO – Overview: Allocation Methods](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/ef0dd153c9684608e10000000a174cb4.html).

Trong SAP ERP/ECC, có mô hình cost element master riêng. Trong S/4HANA, cost element được tích hợp vào G/L account; secondary cost cũng là một loại G/L account. Khi nói “giữ cost element” trong bài, trên S/4HANA cần đọc tài khoản tương ứng theo mô hình tích hợp. Không áp kết luận “secondary không nằm trong chart of accounts” của mô hình ECC cho S/4HANA.

### 2.3. Giữ tài khoản gốc không có nghĩa giữ nguyên đối tượng

Distribution và reposting có thể giữ mã tài khoản/cost element nhưng chuyển nơi chịu phí. Bản chất “điện”, “điện thoại” hoặc “dịch vụ mua ngoài” tiếp tục nhận biết ở receiver. Account assignment đã thay đổi nên báo cáo từng bộ phận cũng thay đổi.

Assessment dùng assessment account theo thiết kế. Receiver nhìn thấy khoản dịch vụ phân bổ dưới tài khoản đó; các dòng nguồn vẫn tồn tại ở nơi ghi nhận ban đầu và có thể được truy theo chứng từ, nguồn và thông tin run. Không nói “assessment xóa chứng từ gốc”. Điều thay đổi là cách **chi phí nhận được biểu diễn trên receiver**, không phải việc lịch sử nguồn bị xóa.

### 2.4. Quy ước tính và phạm vi của tổng

Trừ khi nói khác, bảng dùng quy ước chi phí Nợ là dương, ghi giảm chi phí Có là âm. Dấu hiển thị trên báo cáo thực tế có thể khác; cần đọc thiết lập trước khi tính.

Một tổng chỉ có ý nghĩa khi biết phạm vi:

- Tổng primary nguồn không tự bằng tổng chi phí thuần của từng receiver sau allocation.
- Tổng debit các receiver không phải chi phí mua ngoài phát sinh thêm của công ty.
- Tổng của một sender có secondary cost từ nơi khác đến không tự đại diện toàn bộ chi phí kinh tế của công ty.
- Tổng chi phí nội bộ chuyển giữa các đối tượng trong một phạm vi kín có debit và credit đối ứng; settlement ra tài sản cần thêm đối chiếu bên Asset Accounting.

Nếu tổng chi phí nguồn là 100 và chuyển toàn bộ nội bộ, không cộng 100 nguồn với 100 receiver để kết luận 200. Cần giữ cả credit sender khi tính tổng thuần.

## 3. Bảng chọn phương pháp theo mục đích

| Câu hỏi nghiệp vụ | Phương pháp thường cần xem xét | Receiver nhìn thấy gì? | Bằng chứng quyết định |
|---|---|---|---|
| Một khoản đúng về số tiền, tài khoản và chứng từ nguồn nhưng gán sai đối tượng CO? | Reposting/điều chỉnh account assignment bằng chức năng được hỗ trợ | Chi phí được chuyển sang đối tượng đúng, thường giữ cost element gốc trong phạm vi manual reposting primary | Dòng gốc, phạm vi lỗi, chứng từ điều chỉnh và reference |
| Chi phí primary đã chủ động tập trung, cần chia theo driver và giữ chi tiết loại chi phí? | Distribution | Original cost elements/accounts | Cycle/segment, nguồn, driver, dòng theo từng tài khoản |
| Chi phí cần gom thành dịch vụ quản trị ở bên nhận, có thể gồm primary và secondary? | Assessment hoặc chức năng overhead allocation tương ứng | Assessment secondary cost element/account | Assessment account, sender scope, receiver rule, run và line item |
| Một order/WBS hoặc sender phù hợp cần kết chuyển chi phí đã tập hợp theo vòng đời và quy tắc receiver? | Settlement | Theo allocation structure và receiver; có thể dùng tài khoản settlement hoặc original cost element khi được thiết kế | Settlement rule/profile, allocation structure, loại receiver, kỳ và chứng từ |
| Có lỗi thuế, sai nhà cung cấp, sai giá trị hóa đơn hoặc sai tài khoản gốc? | Trước hết sửa nghiệp vụ ở ứng dụng nguồn | Theo chứng từ nguồn đã xử lý đúng | Chứng từ gốc và các bước tích hợp; một reposting CO chưa đủ |
| Cần phân bổ số giờ và định giá hoạt động? | Xem activity allocation riêng | Tài khoản hoạt động cùng số lượng/giá trị | Activity type, quantity, unit, price và allocation account |

Bảng là cách định hướng phân tích, không thay cho kiểm tra loại đối tượng và phạm vi ứng dụng của release. Một tình huống có thể cần nhiều bước, nhưng mỗi bước phải có mục đích, dữ liệu nguồn và đối ứng riêng.

### 3.1. Bốn câu hỏi ngắn để ra quyết định

1. **Dữ liệu đang sai hay được chủ động tập hợp ở đây?** Sai account assignment cần xem correction; chủ động tập hợp cần xem allocation/settlement.
2. **Receiver có cần biết từng bản chất chi phí gốc không?** Nếu có, xem khả năng giữ original cost elements; nếu nhận một dịch vụ tổng hợp, assessment có thể phù hợp.
3. **Sender là một điểm thu gom chi phí dùng chung hay một đối tượng theo dõi công việc/dự án?** Vòng đời order/WBS và settlement rule có thể là yếu tố quyết định.
4. **Receiver còn nằm trong CO hay chuyển sang tài sản/đối tượng ngoài CO?** Điều này ảnh hưởng tài khoản, cấu hình và phép đối chiếu.

Không chọn phương pháp chỉ vì nó làm số dư sender về 0 nhanh hơn. Một sender có số dư bằng 0 vẫn có thể đã chuyển sai tài khoản, sai receiver hoặc sai phần đủ điều kiện.

## 4. Reposting: sửa nơi ghi nhận hoặc chuyển khoản thu gom có chủ đích

### 4.1. Manual reposting và phạm vi lỗi phù hợp

Manual reposting primary costs thường dùng để chuyển một giá trị từ đối tượng CO đang mang sai sang đối tượng đúng, giữ cost element ban đầu. Trước khi làm, cần chắc rằng lỗi nằm trong account assignment CO và chức năng được chọn hỗ trợ đầy đủ phạm vi liên quan.

SAP nhấn mạnh nên sửa lỗi tại application component nơi lỗi phát sinh; transaction-based reposting CO phù hợp với lỗi về đối tượng kế toán chi phí trong phạm vi được hỗ trợ. [SAP – Reposting Costs and Revenues Manually](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/19d6d05275820226e10000000a4450e5-2391.html).

Ví dụ, hóa đơn có sai số tiền, thuế hoặc nhà cung cấp thì chuyển cost center không sửa các nội dung đó. Nếu nguồn là một quy trình tích hợp có asset, inventory, project billing hoặc các bước tiếp theo, cần đánh giá xử lý tại nguồn và ảnh hưởng tích hợp. Không coi reposting là lối tắt chung cho mọi sai sót FI/MM/SD/PP.

Cũng không coi mọi ứng dụng có tên “reassign” hay “manual allocation” đều có cùng phạm vi với manual primary reposting. Đọc đúng chức năng được hỗ trợ và category; bài này không dùng tên ứng dụng để mở rộng tùy ý khả năng giao dịch.

### 4.2. Reposting line items giúp liên kết với dòng gốc

Một lựa chọn quan trọng là reposting có tham chiếu các line item cụ thể. Tài liệu ERP mô tả khả năng chọn dòng CO liên quan chứng từ primary, chuyển toàn bộ hoặc một phần và tạo liên kết reference giữa dòng gốc với chứng từ điều chỉnh. [SAP ERP – Reposting Line Items](https://help.sap.com/docs/SAP_ERP_SPV/b42281c1645049a4b07c0ab25ec8b899/0d0cd553088f4308e10000000a174cb4.html).

Điều người kiểm tra cần xác nhận:

- Khoản được chuyển có thuộc đúng chứng từ và dòng nguồn không?
- Số tiền chuyển là toàn bộ hay một phần; đã chuyển trước đó chưa?
- Đối tượng gửi/nhận thực sự là gì, có hợp lệ ở kỳ/ngày tương ứng không?
- Account/cost element được giữ đúng theo nghiệp vụ không?
- Có reference đủ để giải thích tại sao dòng hiện tại khác account assignment ban đầu không?
- Có luồng downstream cần xử lý trước hoặc sau correction không?

Kết quả không có nghĩa trường cost center trên mọi chứng từ nguồn được viết lại. Cần phân biệt chứng từ gốc được lưu, chứng từ điều chỉnh và cách báo cáo phản ánh các dòng đó.

### 4.3. Periodic reposting không đồng nghĩa lỗi nhập liệu

Periodic reposting có thể là một posting aid theo thiết kế: FI ghi chi phí vào điểm thu gom, cuối kỳ phân lại đến các đối tượng thực sự sử dụng. Khi đó việc tập hợp ban đầu không phải lỗi. Phương pháp vẫn giữ original cost element trong phạm vi được mô tả.

Trong mô hình ERP được tài liệu mô tả, periodic reposting có nội dung thông tin tổng hợp về sender khác distribution; chi tiết nguồn có thể cần đọc line item thay vì trông đợi cùng một phân tích sender trên totals. Vì vậy không diễn đạt rằng periodic reposting “không có dấu vết” hoặc “không ghi dòng sender”. [SAP ERP – Periodic Reposting](https://help.sap.com/docs/SAP_ERP/bd635fb8b3664454b7e632e57d55786f/c1a801520f019c33e10000000a44538d.html).

Chọn periodic reposting hay distribution không chỉ dựa trên việc một lần chạy được thực hiện cuối tháng. Phải xem mục đích điểm thu gom, yêu cầu truy nguyên sender và chức năng thực tế. Manual reposting cũng có thể được thực hiện cuối tháng nhưng vẫn là sửa một dòng cụ thể.

### 4.4. Ca R độc lập: chuyển một phần chi phí gán nhầm

Môi trường giả định R610, company code 6101, controlling area CR61, kỳ 04/N. Tất cả giá trị bằng **triệu VND**. Chỉ xét một chứng từ nguồn INV-R61: 24 triệu dịch vụ mua ngoài trên primary account 641610. Số tiền, tài khoản, nhà cung cấp và phần nghiệp vụ nguồn đã được xác nhận đúng. Không có thuế, tỷ giá, liên công ty, khác biệt profit center hoặc luồng sau bị ảnh hưởng trong ca.

Chi phí ban đầu đang ở CC-R61. Hồ sơ trách nhiệm được duyệt xác định CC-R61 chỉ chịu 15, CC-R62 phải chịu 9. Chưa có correction hoặc allocation nào khác.

```text
Giá trị gốc       = 24
Phần cần chuyển   = 9
CC-R61 còn lại    = 24 − 9 = 15
CC-R62 nhận       = 9
Tổng hai đối tượng = 15 + 9 = 24
```

Diễn giải tác động, không phải mẫu bút toán FI thủ công:

| Dòng | Account | Đối tượng | Giá trị chi phí |
|---|---|---|---:|
| Nguồn | 641610 | CC-R61 | +24 |
| Reposting giảm nơi sai | 641610 | CC-R61 | −9 |
| Reposting tăng nơi đúng | 641610 | CC-R62 | +9 |
| Tổng thuần | 641610 | Cả hai cost center | **24** |

Điều cần kiểm là khoản 9 thuộc đúng INV-R61 và chưa được điều chỉnh, chứ không phải tìm một số dư bất kỳ 9 triệu ở sender. Chọn line item có tham chiếu phù hợp giúp việc bàn giao dễ giải thích hơn.

Không đổi account sang một assessment account chỉ vì cần chuyển chi phí. Cũng không nhập thêm một hóa đơn 9 triệu cho CC-R62: làm vậy có thể tăng phải trả và chi phí mua ngoài thay vì chuyển trách nhiệm của khoản đã có.

### 4.5. Khi reposting không đủ

Nếu sau khi xem INV-R61 phát hiện toàn bộ 24 triệu thực ra dùng sai tài khoản chi phí, đề bài không còn chỉ là sai cost center. Nếu cần sửa tax hoặc liên quan đối tượng tài sản, càng phải quay lại quy trình nguồn. Khi đó, dừng lựa chọn correction đơn giản và xác định phương án xử lý các chứng từ liên quan.

Một kết luận tốt là: “Trong phạm vi lỗi chỉ ở đối tượng CO đã xác nhận, chuyển 9 bằng chức năng có tham chiếu và đối chiếu lại 15/9.” Một kết luận quá rộng là: “Reposting luôn sửa được mọi thông tin của hóa đơn.”

## 5. Distribution: chia chi phí nhưng giữ bản chất chi phí gốc

### 5.1. Khi nào cần distribution?

Một cost center tiện ích có thể được chủ động dùng để tập hợp hóa đơn điện, điện thoại hoặc thuê mặt bằng. Các bộ phận sử dụng phải chịu phần của mình và cần nhìn thấy riêng từng loại chi phí ở receiver. Trong mô hình CO cost center accounting kinh điển, distribution là lựa chọn cần xem xét cho các primary costs này.

Nội dung cần giữ không chỉ là tổng số tiền mà còn là **original cost element/account**. Nếu điện và điện thoại là hai tài khoản khác nhau ở sender, receiver tiếp tục nhận điện và điện thoại riêng theo phương pháp này. Bản chất chi phí không bị thay bằng một assessment account.

Phải kiểm tra phạm vi nguồn và loại giá trị mà chức năng cho phép. Không lấy kết luận của classic distribution để khẳng định mọi allocation context mới trong mọi release đều có cùng tập loại account và receiver. Khi dùng Universal Allocation, đọc đúng context và loại allocation được triển khai.

### 5.2. Thành phần cần đọc trong một cycle

Một cycle có thể có nhiều segment. Với từng segment liên quan, cần đọc:

| Thành phần | Câu hỏi kiểm tra |
|---|---|
| Hiệu lực và kỳ chạy | Segment có áp dụng cho kỳ actual/plan đang xét không? |
| Sender | Đúng cost center hoặc tập sender được thiết kế chưa? |
| Sender accounts/group | Bao gồm tài khoản nào, có interval hoặc nhóm con không? |
| Sender rule | Lấy posted amount, fixed amount hay cách được hỗ trợ nào khác? |
| Phần được phân bổ | Lấy toàn bộ hay một phần; có phần giữ lại hợp lệ không? |
| Receiver | Đúng các đối tượng nhận, có bị bỏ sót hoặc thêm nhầm không? |
| Receiver rule | Fixed percentages, fixed portions, variable portions hay cơ chế khác? |
| Driver/tracing factor | Kỳ, đơn vị và dữ liệu cơ sở có đúng không? |
| Chế độ run | Test hay actual; trạng thái và reference là gì? |

SAP phân biệt sender rules với receiver rules; receiver tracing factors có thể dựa trên dữ liệu actual/plan, statistical key figures hoặc các cơ sở phù hợp. Không suy phần nhận chỉ từ tên driver. [SAP ERP – Sender and Receiver Rules for Periodic Repostings/Allocations](https://help.sap.com/docs/SAP_ERP_SPV/b42281c1645049a4b07c0ab25ec8b899/400dd553088f4308e10000000a174cb4.html).

Nếu driver là diện tích, cần biết diện tích của kỳ nào và phạm vi nào. Nếu driver là số nhân viên, phải biết quy tắc headcount và receiver bị thiếu dữ liệu. Đừng lấy một tỷ lệ trông có vẻ hợp lý để thay cho dữ liệu đã duyệt.

### 5.3. Ca D độc lập: giữ riêng điện và điện thoại

Môi trường D620, company code 6201, controlling area CD62, kỳ 05/N. Tất cả số tiền bằng **triệu VND**, cùng currency và phạm vi actual. Sender CC-D60 có 90 điện trên account 611620 và 30 điện thoại trên account 642620. Hai account đều là primary phù hợp. Không có secondary cost, thuế, tỷ giá, luồng khác hoặc số dư trước kỳ trong ca.

Thiết kế phân bổ toàn bộ 120 từ CC-D60 sang CC-D61 và CC-D62. Driver được duyệt của kỳ là 24 và 16 đơn vị sử dụng, không phải số tiền.

```text
Tổng driver = 24 + 16 = 40
Tỷ lệ D61   = 24/40 = 60%
Tỷ lệ D62   = 16/40 = 40%

Điện:       D61 = 90 × 60% = 54; D62 = 90 × 40% = 36
Điện thoại: D61 = 30 × 60% = 18; D62 = 30 × 40% = 12
Tổng nhận:  D61 = 72; D62 = 48
```

Dòng distribution phải giữ đúng từng tài khoản:

| Account | Sender CC-D60 | Receiver CC-D61 | Receiver CC-D62 | Tổng thuần luồng chuyển |
|---|---:|---:|---:|---:|
| 611620 – Điện | −90 | +54 | +36 | 0 |
| 642620 – Điện thoại | −30 | +18 | +12 | 0 |
| Tổng | −120 | +72 | +48 | **0** |

Kết hợp với dòng nguồn, sender còn 0, D61 chịu 72 và D62 chịu 48; tổng ba đối tượng là 120. Receiver không cần account category 42 để giữ những dòng điện/điện thoại này.

### 5.4. Kiểm tra kết quả bằng hai cấp chi tiết

Kiểm tra theo tổng đối tượng:

```text
0 + 72 + 48 = 120
```

Kiểm tra theo tài khoản và đối tượng:

- 611620 ở receiver phải là 54 và 36.
- 642620 ở receiver phải là 18 và 12.
- Sender được giảm đúng 90 và 30.
- Không có assessment account thay thế hai original accounts trong phương án này.

Chỉ kiểm 72/48 chưa đủ nếu receiver cần đúng bản chất chi phí. Một lỗi mapping có thể cho tổng đúng nhưng điện và điện thoại bị đổi chỗ. Chỉ kiểm tổng theo account cũng chưa đủ nếu tỷ lệ giữa D61 và D62 bị đảo.

### 5.5. Phần giữ lại không tự là lỗi

Nếu thiết kế khác yêu cầu sender giữ phần chi phí tự sử dụng, số dư sender không nhất thiết bằng 0. Phải biết phần được phân bổ hoặc receiver share trước khi đánh giá. Trong **ca D đã cho**, nguồn đủ điều kiện là 120 và được phân bổ 100%, nên sender 0 là kết quả mong đợi. Không biến điều kiện của ca thành quy tắc cho mọi cycle.

Một driver bằng 0, thiếu dữ liệu hoặc không hợp lệ cũng không tự có một cách xử lý chung. Đọc thông báo và quy tắc của chức năng; làm rõ dữ liệu cơ sở rồi mới chạy actual. Không tự điền số 1 cho mọi receiver chỉ để cycle chạy được.

## 6. Assessment: chuyển chi phí dưới tài khoản dịch vụ nội bộ

### 6.1. Mục đích và cách receiver nhìn thấy chi phí

Assessment phù hợp khi bên nhận cần một khoản chi phí dịch vụ nội bộ được gom theo thiết kế, thay vì phải giữ từng bản chất nguồn ở receiver. Phương pháp có thể dùng nguồn primary và secondary trong phạm vi CO được hỗ trợ, rồi ghi qua assessment cost element/account.

Trong chức năng overhead allocation được SAP Learning mô tả, segment dùng G/L account loại Secondary Costs với category 42; sender được credit và receiver được debit dưới assessment account. [SAP Learning – Analyzing Overhead Allocation Cycles](https://learning.sap.com/courses/explaining-cost-center-accounting/analyzing-overhead-allocation-cycles_a7f00fe8-713d-4818-aa24-bad313b1199d).

Không hiểu “gom chi phí” là nhất thiết toàn công ty chỉ được có một assessment account. Thiết kế có thể có nhiều nhóm dịch vụ hoặc segment với tài khoản khác nhau. Phải giữ mức chi tiết có ý nghĩa cho quản trị và truy nguyên; không tạo quá nhiều tài khoản chỉ để mô phỏng lại từng tài khoản nguồn nếu mục đích là giữ nguyên bản chất theo distribution.

### 6.2. Nguồn vẫn truy được, nhưng receiver account khác nguồn

Khi receiver có 45 triệu trên account assessment, không thể chỉ nhìn account đó để biết bao nhiêu là lương, điện hay chi phí nhận từ một cost center khác. Cần đi qua run, segment, sender scope và dòng nguồn.

Điều này không đồng nghĩa mất khả năng kiểm toán hay xóa dữ liệu nguồn. Tài liệu SAP về overhead allocation phân biệt việc original cost elements không hiển thị như tài khoản gốc trên receiver với thông tin sender/receiver được lưu trong controlling document. [SAP – Overhead Allocation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/ed7435b7d60d40799a62f8080f7c317b.html?locale=en-US).

Khi báo cáo receiver cần đầy đủ chi phí sau assessment, nhóm account phải bao quát account assessment liên quan. Báo cáo chỉ chọn original primary accounts có thể bỏ qua debit receiver và credit sender, nên không trả lời đầy đủ câu hỏi trách nhiệm sau phân bổ.

### 6.3. Ca A độc lập: dịch vụ tổng hợp có cả primary và secondary

Môi trường A630, company code 6301, controlling area CA63, kỳ 06/N. Tất cả số tiền bằng **triệu VND**. Chỉ xét sender CC-A60 và ba receiver CC-A61, CC-A62, CC-A63; ba receiver chưa có số dư khác trong ca.

Trước assessment, CC-A60 có:

| Thành phần nguồn | Giá trị |
|---|---:|
| Primary costs đủ điều kiện | 90 |
| Secondary costs nhận từ một luồng trước, đã xác nhận hợp lệ | 60 |
| Tổng số dư được thiết kế lấy vào assessment này | **150** |

Luồng trước tạo ra secondary 60 nằm ngoài chi tiết ca. Vì vậy, 150 là **tổng số dư trong phạm vi đối tượng đang phân bổ**, không phải kết luận công ty đã mua ngoài thêm 150. Nếu đối chiếu toàn công ty, cần bao quát cả đối ứng upstream của 60.

Thiết kế assessment chuyển toàn bộ 150 theo fixed portions 3:5:2, dùng account 942630 loại Secondary Costs/category 42 trong mô hình S/4HANA giả định.

```text
Tổng phần = 3 + 5 + 2 = 10
A61 nhận = 150 × 3/10 = 45
A62 nhận = 150 × 5/10 = 75
A63 nhận = 150 × 2/10 = 30
```

| Dòng assessment | Account | Đối tượng | Giá trị |
|---|---|---|---:|
| Ghi giảm nguồn | 942630 | CC-A60 | −150 |
| Ghi tăng nhận | 942630 | CC-A61 | +45 |
| Ghi tăng nhận | 942630 | CC-A62 | +75 |
| Ghi tăng nhận | 942630 | CC-A63 | +30 |
| Tổng thuần | 942630 | Cả bốn đối tượng | **0** |

Sau khi cộng số dư trước phân bổ, CC-A60 về 0; các receiver mang 45, 75 và 30. Tổng trong phạm vi bốn đối tượng vẫn 150.

Receiver không xuất hiện 27 primary và 18 secondary như hai tài khoản nguồn riêng chỉ vì 45 có thể tách theo tỷ lệ 90/150 và 60/150. Đó là một phép phân tích nguồn nếu được thiết kế, không phải mặc định những dòng account nguyên gốc được assessment tạo ra ở receiver.

### 6.4. Những lựa chọn sai thường gặp

**Đổi assessment sang distribution mà không xem nguồn.** Trong mô hình kinh điển đang dùng để so sánh, 60 secondary không được xử lý như primary distribution. Nếu chỉ chuyển 90 rồi nói đã phân bổ đủ dịch vụ 150, kết quả thiếu 60 so với mục đích.

**Dùng account category 43 vì cùng là secondary.** Category phục vụ nghiệp vụ khác nhau; activity allocation không tự thay cho assessment. Phải kiểm tra category 42 tại đúng account và phạm vi master của phương pháp được triển khai.

**Gom mọi chi phí vào sender group.** Việc assessment có thể lấy primary và secondary không có nghĩa nên lấy mọi dòng. Chi phí không đủ điều kiện, khoản đã chuyển ở bước khác hoặc đối tượng ngoài phạm vi phải được xử lý theo thiết kế.

**Cộng debit receiver mà bỏ credit sender.** 150 nguồn cộng 150 debit receiver không phải tổng chi phí 300. Credit sender −150 là phần bắt buộc của phép đối chiếu thuần.

## 7. Settlement: kết chuyển đối tượng đã tập hợp chi phí theo quy tắc

### 7.1. Settlement trả lời câu hỏi nào?

Order hoặc WBS có thể được dùng để theo dõi chi phí của một công việc, sự kiện, dự án hay khoản đầu tư. Khi đến kỳ hoặc giai đoạn cần kết chuyển, settlement chuyển phần chi phí thuộc phạm vi xử lý sang receiver theo quy tắc đã cấu hình.

Đây không tự là sửa lỗi. Chi phí được tập hợp đúng trên order để quản lý công việc, rồi settlement đúng đến nơi chịu trách nhiệm cuối cùng hoặc nơi ghi nhận tài sản. Việc sender có số dư trước settlement có thể là bước bình thường của vòng đời.

Receiver có thể là đối tượng CO hoặc các receiver ngoài CO được phép theo loại sender và settlement profile, chẳng hạn fixed asset. Không suy ra mọi order/WBS đều hỗ trợ mọi receiver, và không suy ra mọi settlement đều đưa chi phí ra khỏi CO.

### 7.2. Bốn cấu phần không nên nhầm

| Cấu phần | Vai trò trong kiểm tra | Sai lầm thường gặp |
|---|---|---|
| Settlement profile | Quy định/giới hạn các điều kiện settlement, loại receiver và các thiết lập liên quan theo cấu hình | Có rule là đủ, không cần biết profile có cho phép receiver không |
| Settlement rule | Dữ liệu của sender về receiver, phần được nhận, kiểu settlement và hiệu lực | Rule là một distribution cycle thông thường |
| Allocation structure | Ánh xạ các nhóm source cost elements sang cách settlement phù hợp từng receiver type; có thể theo original cost element hoặc settlement cost element theo cấu hình | Settlement luôn bắt buộc gom mọi nguồn vào một secondary account |
| Source structure, nếu dùng | Phân loại nguồn để điều hướng settlement theo source assignments | Tất cả nguồn luôn có cùng receiver và cùng tỷ lệ |

SAP mô tả allocation structure kiểm soát liên hệ giữa original cost elements và settlement cost elements, đồng thời có lựa chọn settlement bằng original cost elements. Vì vậy, phải đọc cấu hình thực tế thay vì nói rằng mọi settlement đều thay tài khoản gốc. [SAP Learning – Explaining Periodic Credit Postings](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/explaining-periodic-credit-postings).

Một rule đúng receiver nhưng thiếu nguồn trong allocation structure vẫn có thể không xử lý hết chi phí. Một allocation structure đủ nguồn nhưng rule sai receiver vẫn có thể kết chuyển sai trách nhiệm.

### 7.3. PER, FUL và kỳ xử lý

Settlement type thường gặp gồm periodic settlement (PER) và full settlement (FUL), nhưng lựa chọn cụ thể phụ thuộc đối tượng và chức năng. Tài liệu maintenance order của SAP phân biệt PER xét chi phí trong settlement period, còn FUL xét chi phí đến thời điểm/kỳ settlement theo cơ chế đó. [SAP – Working with Settlement Rules](https://help.sap.com/docs/PRODUCT_ID/2dfa044a255f49e89a3050daf3c61c11/b06e157741264b35b6c301b00f0e85ce.html).

Không hiểu FUL là mỗi lần chạy lại đều chuyển lại toàn bộ gross cost từ đầu mà bỏ qua phần đã xử lý. Cần đọc lịch sử settlement, phần đã settled, chi phí mới, processing type và thông báo của run. Quy tắc amount-based, percentage-based, event-based hay các mô hình đặc thù có hành vi riêng.

Phải phân biệt settlement period với posting period và các ngày cần thiết cho receiver. Khi receiver là asset, các ngày giá trị và depreciation areas có thể liên quan. Không thay ngày tùy ý chỉ để thông qua kiểm tra kỳ.

### 7.4. Ca S1 độc lập: settlement nội bộ từ order

Môi trường S640, company code 6401, controlling area CS64, kỳ 07/N. Số tiền bằng **triệu VND**. Sender ORD-ST64 đang có số dư đủ điều kiện settlement 180; các phần đã settled trước đó bằng 0 trong ca. Các receiver CC-ST64 và WBS-ST64 chưa có chi phí khác.

Thiết kế được duyệt:

- Settlement nội bộ, 40% sang CC-ST64 và 60% sang WBS-ST64.
- Profile cho phép cả hai receiver; rule có hiệu lực đúng kỳ.
- Allocation structure trong ca dùng settlement account 921640 phù hợp internal settlement, category 21 theo thiết kế đã xác nhận.
- Không có thuế, tỷ giá, liên công ty, WIP, variance hay loại nguồn bị loại trừ.
- Tất cả 180 thuộc phạm vi phải chuyển; không có phần giữ lại.

```text
CC-ST64 nhận  = 180 × 40% = 72
WBS-ST64 nhận = 180 × 60% = 108
Order giảm   = 72 + 108 = 180
Order còn    = 180 − 180 = 0
```

| Vai trò | Account theo thiết kế ca | Đối tượng | Giá trị chi phí |
|---|---|---|---:|
| Credit sender | 921640 | ORD-ST64 | −180 |
| Debit receiver | 921640 | CC-ST64 | +72 |
| Debit receiver | 921640 | WBS-ST64 | +108 |
| Tổng thuần settlement nội bộ | | Ba đối tượng | **0** |

Tổng số dư ba đối tượng sau settlement là 180, thay cho 180 trên order trước đó. Kết quả không tạo thêm hóa đơn hoặc khoản chi tiền 180.

Không lấy account 921640/category 21 của ca làm quy tắc bắt buộc cho mọi settlement. Nếu một thiết kế khác cho phép settle by original cost element, cần kiểm tra kết quả theo allocation structure đó. Nếu receiver là tài sản, còn phải xem external settlement và hạch toán FI-AA liên quan.

### 7.5. Ca S2 độc lập: phần được vốn hóa và phần tiếp tục là chi phí

Môi trường I650, company code 6501, kỳ 08/N, cùng currency VND. Ca này dùng mô hình đầu tư đã được cấu hình và phê duyệt; không dùng để xác định tiêu chuẩn vốn hóa ngoài thực tế. Mọi số tiền bằng **triệu VND**.

Order đầu tư ORD-IN65 đã tập hợp 500 chi phí ban đầu từ các chứng từ nguồn hợp lệ. Để đơn giản hóa phép đối chiếu, giả định trước settlement 500 đã được ghi nhận dưới các tài khoản chi phí và khoản phải trả liên quan vẫn là 500, chưa có thanh toán. Không có thuế, tỷ giá, depreciation, số dư kỳ trước hoặc định giá khác trong ca.

Theo phân loại **đã được duyệt trong dữ kiện**:

- 400 đủ điều kiện chuyển sang asset under construction AUC-IN65.
- 100 không được vốn hóa, phải tiếp tục là chi phí của CC-IN65.
- Cấu hình source assignments/allocation và settlement rules của ca hỗ trợ đúng hai phần này; không áp 80%/20% tùy ý lên một nguồn chưa được phân loại.
- Giả định settlement xử lý đủ nguồn của ca, không có lỗi hoặc phần bị giữ lại.

Kết quả quản trị và kế toán cần giải thích đồng thời:

| Đối tượng/chỉ tiêu | Trước xử lý | Sau xử lý theo giả định ca |
|---|---:|---:|
| Số dư chi phí còn trên ORD-IN65 | 500 | 0 |
| Chi phí thuần ở CC-IN65 | 0 | 100 |
| Giá trị tăng AUC-IN65 | 0 | 400 |
| Chi phí thuần trên P&L từ tập nguồn này | 500 | 100 |
| Khoản phải trả nguồn, chưa thanh toán | 500 | 500 |

Tác động tổng hợp cần có là 100 tiếp tục ở nơi chịu chi phí và 400 chuyển thành giá trị tài sản. Phần vốn hóa làm phát sinh chứng từ liên quan Asset Accounting/FI theo account determination của thiết kế; không thể mô tả nó chỉ là một dòng CO chuyển cost center.

Về phân tích tổng hợp, 500 chi phí ban đầu được đối chiếu với 100 chi phí còn lại và 400 giá trị tài sản. Không cộng 500 nguồn + 100 receiver + 400 asset để thành 1.000, vì đã bỏ qua các dòng credit/offset của settlement.

Một diễn giải tổng hợp cho phần vốn hóa là tăng tài sản 400 và ghi nhận đối ứng vốn hóa/giảm chi phí theo thiết kế. Không dùng diễn giải này làm mẫu nhập tay cố định cho mọi hệ thống: account determination, asset class, depreciation area và luồng settlement quyết định các dòng thực tế.

### 7.6. Settlement không phải payment, cũng không luôn là capitalization

Trong ca S2, khoản phải trả vẫn 500 vì settlement không tự thanh toán nhà cung cấp. Người dùng phải kiểm tra công nợ và thanh toán theo quy trình riêng; không lấy thông báo settlement thành công làm bằng chứng tiền đã ra khỏi ngân hàng.

Trong ca S1, không có tài sản được tạo chỉ vì tên nghiệp vụ là settlement. Đây là kết chuyển nội bộ sang cost center/WBS. Ngược lại, với ca S2, không thể khẳng định chi phí P&L của công ty luôn giữ nguyên 500 như một allocation thuần nội bộ: phần 400 được vốn hóa theo giả định đã duyệt.

### 7.7. Sender còn số dư: phải tìm lý do trước khi sửa

Sender chưa về 0 có thể do:

- Chỉ một phần nguồn thuộc kỳ hoặc loại settlement đang chạy.
- Tỷ lệ/rule cho phép chuyển một phần theo profile.
- Có chi phí mới sau lần settlement trước.
- Nguồn không được bao quát hoặc có thông báo lỗi.
- Rule chưa đúng hiệu lực hoặc receiver không hợp lệ.
- Phần giữ lại có chủ đích trong thiết kế.

Tài liệu SAP về settlement parameters cho biết profile có thể kiểm soát việc periodic settlement phải đủ 100% hay được thấp hơn, cùng lựa chọn cách ánh xạ source cost elements. Vì vậy, số dư còn lại phải được đối chiếu với chính sách và log, không tự tạo một dòng điều chỉnh cho bằng 0. [SAP ERP – Settlement Parameters](https://help.sap.com/docs/SAP_ERP_SPV/344eeec6ef34438dbce0a2cb90701130/3d87d0531d8b4208e10000000a174cb4.html?version=6.06.33).

## 8. Tổ chức thứ tự xử lý để không chuyển tiếp sai sót

### 8.1. Correction trước bước dùng dữ liệu đó làm nguồn

Nếu một dòng chi phí đang gán nhầm vào sender của distribution, chạy distribution trước khi correction sẽ chuyển sai chi phí sang nhiều receiver. Sau đó chỉ sửa dòng nguồn có thể chưa đủ vì các dòng phân bổ đã tạo vẫn tồn tại.

Trình tự phải dựa vào phụ thuộc:

1. Xác nhận và xử lý chứng từ nguồn/account assignment thuộc phạm vi lỗi.
2. Kiểm tra nguồn sạch của từng cycle/segment.
3. Thực hiện allocation theo thiết kế và kiểm tra kết quả.
4. Thực hiện settlement cho sender đã đủ điều kiện và có dữ liệu cần thiết.
5. Đối chiếu báo cáo sau toàn bộ chuỗi đã thực hiện.

Đây là logic phụ thuộc của một chuỗi có dùng kết quả bước trước, không phải lịch bắt buộc cho mọi tổ chức. Nếu một order không nhận chi phí từ cycle đó, không tự thêm phụ thuộc không có trong thiết kế.

### 8.2. Ca C độc lập: correction rồi distribution rồi settlement

Môi trường C660, kỳ 09/N, đơn vị **triệu VND**. Dùng chức năng classic CO đã được xác nhận hỗ trợ các đối tượng của ca. Không có thuế, tỷ giá, phát sinh khác hoặc số dư trước kỳ.

Dữ kiện ban đầu:

- CC-C60 đang có 100 primary costs; 20 trong đó gán nhầm, thực sự thuộc ORD-C66.
- ORD-C66 còn có 10 chi phí ghi trực tiếp đúng.
- CC-C61 và CC-C62 chưa có chi phí.
- Sau correction, toàn bộ chi phí hợp lệ còn trên CC-C60 phải distribution: 75% cho CC-C61, 25% cho ORD-C66, giữ original cost elements.
- Sau đó ORD-C66 settle toàn bộ số dư đủ điều kiện sang CC-C62 bằng thiết kế nội bộ đã được duyệt.
- Nguồn, account assignment, rule và receiver đều hợp lệ ngoài lỗi 20 đã nêu.

Bước 1: repost đúng 20 từ CC-C60 sang ORD-C66.

```text
CC-C60 = 100 − 20 = 80
ORD-C66 = 10 + 20 = 30
Tổng = 110
```

Bước 2: distribution đúng nguồn 80.

```text
CC-C61 nhận = 80 × 75% = 60
ORD-C66 nhận thêm = 80 × 25% = 20

CC-C60 = 80 − 80 = 0
CC-C61 = 60
ORD-C66 = 30 + 20 = 50
Tổng = 0 + 60 + 50 = 110
```

Bước 3: settlement nội bộ 50 từ ORD-C66 sang CC-C62.

| Đối tượng | Cuối chuỗi |
|---|---:|
| CC-C60 | 0 |
| CC-C61 | 60 |
| ORD-C66 | 0 |
| CC-C62 | 50 |
| Tổng phạm vi kín | **110** |

Nếu distribution nhầm 100 trước correction, nó chuyển 75 sang CC-C61 và 25 sang order, trong đó có một phần của 20 vốn không nên nằm trong nguồn chia. Phải phân tích và xử lý các bước đã ghi theo phụ thuộc; không đơn giản nhập một reposting 20 ở cuối rồi kết luận chuỗi tự trở về đúng.

Trong ca này không có assessment. Không bổ sung assessment trên cùng 80 chỉ để sử dụng đủ bốn phương pháp. Mỗi bước có mục đích riêng; một chuỗi nghiệp vụ đúng không cần dùng tất cả phương pháp đang học.

## 9. Đọc cấu hình và chứng từ theo một quy trình thống nhất

### Bước 1 — Ghi mục đích thành câu có thể kiểm chứng

Ví dụ:

> Chuyển 9 triệu của dòng dịch vụ INV-R61 từ đối tượng gán nhầm sang đối tượng đúng, giữ bản chất chi phí.

Hoặc:

> Chia 120 triệu primary tiện ích theo driver kỳ 05/N, receiver giữ riêng điện và điện thoại.

Hoặc:

> Kết chuyển phần đủ điều kiện của order đầu tư sang tài sản và đưa phần không vốn hóa về nơi chịu chi phí theo phân loại đã duyệt.

Câu mục đích quyết định bằng chứng cần đọc. “Chuyển số dư đi chỗ khác” không đủ để chọn phương pháp.

### Bước 2 — Khóa nền tảng và phạm vi

Ghi sản phẩm/release, cách triển khai, môi trường/client, controlling area, company code, chart, kỳ/năm tài chính, ledger, currency, actual/plan, sender và receiver. Không so một lần chạy plan với báo cáo actual, hoặc lấy company-code currency đối chiếu trực tiếp với controlling-area currency khi có chênh lệch tiền tệ.

Ở S/4HANA, cost element nằm trong G/L account; phải đọc account type/category theo view và phạm vi phù hợp. Ở ECC, cần đối chiếu cost element master theo mô hình của hệ thống. [SAP S/4HANA – Cost Elements](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/82c2b70ff84c4eebb14fe45c12d5aed4.html).

### Bước 3 — Đọc đúng đối tượng điều khiển

| Phương pháp | Các đối tượng điều khiển phải xác định |
|---|---|
| Reposting một khoản | Dòng nguồn, chức năng correction, receiver và tham chiếu |
| Periodic reposting | Cycle/segment, sender scope, receiver rule và thông tin truy nguyên cần giữ |
| Distribution | Cycle/segment, source accounts, sender rule, driver và receiver |
| Assessment | Các thành phần allocation cùng assessment account/category |
| Settlement | Sender master, profile, rule, allocation structure; source structure nếu dùng; receiver và lịch sử settlement |

Không tìm thấy số tiền trong output chưa chứng minh quy trình chưa chạy. Có thể bộ chọn, account group, kỳ hoặc phạm vi đối tượng đang loại dữ liệu.

### Bước 4 — Kiểm tra nguồn và điều kiện trước run

Đối chiếu chi phí phát sinh đủ điều kiện, phần đã correction/allocated/settled, trạng thái đối tượng và kỳ mở. Với driver, kiểm tra cả giá trị 0, missing và dữ liệu bị gán sai receiver. Với settlement, đọc nguồn đã được bao quát và loại receiver được cho phép.

Nếu có nhiều segment, cần xem chúng có lấy trùng tập nguồn ngoài thiết kế hay không. Nếu có quan hệ nhận rồi gửi tiếp hoặc quan hệ vòng, phải hiểu cấu hình thứ tự/iteration của chức năng. Không tự bật iterative chỉ vì muốn sender về 0.

### Bước 5 — Test run khi chức năng hỗ trợ, rồi actual trong phạm vi được phép

Test run giúp kiểm tra lựa chọn và thông báo trước khi ghi sổ. Nó không phải bằng chứng đã có actual posting. Với actual, lưu reference/run ID, trạng thái và số chứng từ liên quan trong hồ sơ kiểm thử được phép.

Không kết luận từ một biểu tượng màu xanh chung: phải biết đó là tạo master thành công, kiểm tra không lỗi hay đã thực hiện posting. Đọc detail và log phù hợp, nhất là các nguồn không được chọn hoặc receiver bị loại.

### Bước 6 — Đối chiếu tối thiểu ba chiều

**Theo nguồn:** đã lấy đúng dòng/tập chi phí, đúng phần và đúng kỳ chưa?

**Theo account và đối tượng:** reposting/distribution giữ account mong đợi chưa; assessment dùng đúng account chưa; settlement có đúng receiver và mapping theo structure chưa?

**Theo giá trị:** sender giảm bao nhiêu, receiver tăng bao nhiêu, phần còn lại có giải thích được không?

Với luồng nội bộ thuần trong phạm vi kín:

```text
Tổng debit receiver − tổng credit sender = 0
Số dư sau = số dư trước + tác động thuần các dòng trong phạm vi
```

Với settlement ra asset, cần thêm kiểm tra asset value và các dòng FI liên quan. Không chỉ dùng công thức tổng chi phí CO để chứng minh toàn bộ luồng FI-AA đúng.

### Bước 7 — Kết luận có giới hạn rõ

Một kết luận đạt phải nói được phương pháp, kỳ, nguồn, đối tượng, account và giá trị đã kiểm chứng. Nếu chỉ xem master/rule mà chưa có kết quả actual, ghi rõ đó là kiểm tra cấu hình; không báo “đã kết chuyển chi phí”.

Nếu thiếu quyền đọc receiver hoặc phần chứng từ FI-AA, nêu rõ bằng chứng còn thiếu. Không suy ra số dư tài sản từ số tiền được test run hiển thị rồi coi như actual asset value.

## 10. Khi cần chạy lại, đảo hoặc sửa sau run

### 10.1. Không có một quy tắc chạy lại áp dụng cho mọi phương pháp

Không nói “chạy lại luôn nhân đôi” hoặc “chạy lại luôn tự an toàn”. Chức năng có thể đảo/thay thế, tính phần chênh, xử lý phần chưa settled hoặc áp điều kiện riêng. Hành vi phụ thuộc phương pháp, release, chế độ chạy, đối tượng và rule.

Tài liệu overhead allocation của SAP mô tả việc lặp các allocation theo kỳ trong phạm vi chức năng đó có cơ chế xử lý lại line items. Điều này không cho phép tự chạy lại một manual reposting hoặc một giao dịch khác mà chưa xem lịch sử. Với settlement cũng phải đọc phần đã xử lý và processing type; đặc biệt các rule theo amount hoặc cơ chế event-based có điều kiện riêng.

Trước khi chạy lại, xác nhận:

- Lần trước là test hay actual?
- Lần trước đã tạo những chứng từ nào và trạng thái hiện tại ra sao?
- Dữ liệu nguồn hoặc rule đã thay đổi gì?
- Có bước downstream đã dùng kết quả cũ không?
- Chức năng hỗ trợ rerun/reversal theo cách nào?
- Kết quả mong đợi sau xử lý lại là bao nhiêu, ở từng đối tượng và account?

### 10.2. Không sửa bằng một bút toán không liên hệ với nguồn

Nếu tỷ lệ assessment sai, nhập một dòng FI trên secondary account để bù cho receiver có thể che sai lệch mà không xử lý run gốc. Nếu settlement ra asset sai receiver, đổi số trên báo cáo CO không sửa asset value đã ghi. Cần dùng công cụ correction/reversal phù hợp và theo dõi những chứng từ liên quan.

Khi đảo chuỗi, phải đánh giá thứ tự phụ thuộc. Ví dụ settlement đã nhận từ distribution; đảo distribution có thể để lại số liệu settlement không còn tương ứng nguồn. Phương án xử lý phải được xác định theo chức năng và trạng thái thực tế, rồi thử trong môi trường được phép.

### 10.3. Master/rule mới không tự viết lại mọi lịch sử

Đổi receiver trong rule hoặc thêm account vào nhóm không đồng nghĩa những chứng từ đã ghi sẽ tự đổi. Nhóm báo cáo thay đổi có thể làm dữ liệu cũ được chọn khác đi, nhưng account assignment và giá trị lưu trên chứng từ vẫn phải được xử lý qua nghiệp vụ khi cần correction.

Với settlement rule, những thay đổi sau khi đã chạy còn có thể chịu giới hạn. Tài liệu SAP nêu cần xác định rule trước lần settlement đầu tiên và việc thay đổi sau đó có giới hạn. [SAP ERP – Distribution Rule](https://help.sap.com/docs/SAP_ERP/8cf202ad62c04521b934c06b4a898efd/3a87d0531d8b4208e10000000a174cb4.html).

## 11. Công cụ SAP: tìm theo chức năng và release

Các tên sau chỉ là ví dụ trong môi trường có hỗ trợ; chúng không phải cam kết mọi công cụ đều có trên mọi phiên bản hoặc đủ quyền dùng.

| Nhu cầu | Ví dụ công cụ kinh điển/ứng dụng | Phải xác nhận |
|---|---|---|
| Manual primary cost reposting | KB11N; Reassign Costs and Revenues trong phạm vi được hỗ trợ | Chức năng, loại account, đối tượng, tham chiếu và reversal |
| Periodic reposting actual | KSW5 với cycle phù hợp | Kỳ, cycle/segment và source/receiver |
| Distribution actual | KSV5 hoặc chức năng allocation phù hợp | Context, loại đối tượng, tài khoản và rule |
| Assessment actual | KSU5 hoặc overhead allocation tương ứng | Assessment account, context và receiver support |
| Settlement order/project | KO88, CJ88 hoặc ứng dụng settlement tương ứng | Loại sender, profile/rule, kiểu xử lý, kỳ và receiver |
| Đọc kết quả | Line item/report theo account và CO object, allocation/settlement log | Actual/plan, ledger, currency, account group và reference |

Không suy từ việc có Manage Allocations rằng mọi receiver như internal order đều được ứng dụng đó hỗ trợ trong release của bạn. Tài liệu SAP Learning về periodic credit postings nêu các giới hạn và phương án dùng công cụ kinh điển cho phạm vi internal order được mô tả. Cần kiểm tra app/context đúng nhu cầu thay vì ép thiết kế vào một ứng dụng không hỗ trợ.

Mã giao dịch giúp tìm đúng chức năng; nó không thay thế phân tích mục đích. Một người thuộc KSU5 nhưng chọn assessment cho yêu cầu giữ riêng tài khoản điện/điện thoại vẫn có thể đưa ra thiết kế không đáp ứng.

## 12. Ma trận chẩn đoán sai lệch

| Hiện tượng | Kiểm tra ưu tiên | Không kết luận vội |
|---|---|---|
| Receiver thiếu chi phí sau run | Test/actual, kỳ, group, line item, receiver scope | Chắc chắn run chưa chạy |
| Receiver có đúng tổng nhưng sai loại chi phí | Phương pháp, mapping và account kết quả | Tổng đúng nghĩa là đáp ứng chi tiết |
| Sender còn số dư | Phần đủ điều kiện, rule, kỳ, nguồn mới và log | Luôn cần một bút toán cho về 0 |
| Assessment chuyển ít hơn dự kiến | Sender group có đủ primary/secondary cần lấy không? | Tăng tỷ lệ ngay mà không đọc nguồn |
| Distribution không lấy một phần secondary | Phạm vi classic method và bản chất nguồn | Tài khoản secondary chắc chắn bị khóa sai |
| Reposting xong công nợ/thuế vẫn sai | Lỗi có nằm ở ứng dụng nguồn không? | CO correction sửa được mọi phần hóa đơn |
| Order settle sai receiver | Rule hiệu lực, profile, source assignment và log | Đổi report variant sẽ sửa chứng từ |
| Settlement “thành công” nhưng asset chưa tăng | Chế độ run và chứng từ FI-AA actual | Mọi thông báo thành công đều là posting |
| Tổng Nợ/Có cân nhưng trách nhiệm sai | Driver, tỷ lệ, account assignment và đối tượng | Tổng cân là đủ để nghiệm thu |
| Chi phí công ty bị báo gấp đôi | Có cộng nguồn với debit receiver và bỏ credit sender không? | Hệ thống tạo chi phí mua ngoài mới |
| Sửa rule nhưng lịch sử không đổi | Run/correction thực tế, thời điểm hiệu lực | Rule tự sửa mọi chứng từ cũ |
| Cần settlement nhưng chỉ có assessment | Vòng đời sender, receiver, profile và yêu cầu FI-AA | Cứ chuyển được số là hai cách tương đương |

## 13. Ghi nhận kết quả để người khác có thể kiểm tra lại

Một hồ sơ kết quả ngắn nhưng đủ căn cứ nên bao gồm:

| Nội dung | Ví dụ cần ghi |
|---|---|
| Mục đích | Sửa account assignment, giữ bản chất chi phí, gom dịch vụ hay kết chuyển order |
| Phạm vi | Nền tảng/release, môi trường, company code, controlling area, kỳ, ledger, currency |
| Dữ liệu đầu vào | Dòng nguồn, số dư đủ điều kiện, phần đã xử lý, driver và rule |
| Phương pháp và đối tượng điều khiển | Reposting reference, cycle/segment hoặc settlement profile/rule/structure |
| Chế độ chạy | Test hay actual; run ID/reference và trạng thái |
| Kết quả theo dòng | Account, sender, receiver, dấu, giá trị và các chứng từ liên quan |
| Đối chiếu | Nguồn đủ điều kiện, phần sender giảm, phần từng receiver nhận, residual và tổng phạm vi |
| Phần ngoài CO nếu có | Asset value, chứng từ FI-AA và đối ứng; công nợ/tiền chỉ khi thuộc phạm vi kiểm tra |
| Giới hạn | Những object, kỳ hoặc bước chưa đủ bằng chứng |

Ví dụ kết luận phù hợp với ca D:

> Trong môi trường D620 kỳ 05/N, distribution actual đã lấy 120 triệu primary trên hai account, ghi giảm sender 90 điện và 30 điện thoại. D61 nhận 54/18, D62 nhận 36/12 theo tỷ lệ 60%/40%. Các receiver giữ original accounts; tổng phạm vi kín vẫn 120. Kết luận chỉ áp dụng nguồn và kỳ đã kiểm tra.

Ví dụ kết luận phù hợp với ca S2:

> Theo phân loại nguồn đã được duyệt của ca I650, 400 triệu đã chuyển sang AUC-IN65 và 100 triệu tiếp tục là chi phí tại CC-IN65; order không còn phần phải xử lý trong tập nguồn 500 của ca. Đã đối chiếu actual settlement với chứng từ FI-AA. Khoản phải trả nguồn chưa được thanh toán và vẫn là 500 theo dữ kiện.

Nếu mới có test run, thay kết luận bằng “kết quả mô phỏng phù hợp; chưa có bằng chứng actual posting”. Nếu chưa đọc được asset value, không khẳng định vốn hóa đã hoàn tất chỉ từ dòng giảm trên order.

## 14. Bài tập thực hành

Các bài dưới đây **độc lập với nhau và với các ca đã giải**. Đơn vị tiền được ghi rõ. Tự giải trước khi đọc phần đáp án.

### Bài 1 — Chọn theo mục đích

Xác định phương pháp hoặc hướng xử lý ưu tiên cho từng yêu cầu; nêu một bằng chứng quan trọng:

1. Hóa đơn đúng về tài khoản và giá trị nhưng 6 triệu gán nhầm cost center; lỗi chỉ thuộc account assignment CO đã được xác nhận.
2. Chi phí primary tiện ích được tập trung theo thiết kế, receiver phải thấy riêng điện và điện thoại.
3. Chi phí dịch vụ gồm cả primary và secondary, receiver chỉ cần khoản dịch vụ tổng hợp.
4. Order đầu tư cần chuyển phần đủ điều kiện sang tài sản theo rule.
5. Hóa đơn có sai thuế và sai nhà cung cấp.
6. Một rule settlement có các dòng phần trăm được gọi là distribution rules. Có thể kết luận đây là distribution cycle giữ original cost elements không?
7. Một khoản được tập hợp ở điểm thu gom theo thiết kế rồi periodic reposting cuối kỳ. Có thể kết luận chắc chắn ban đầu nhập sai không?
8. Người dùng cần phân bổ giờ công có định giá. Có đủ căn cứ chọn assessment chỉ vì account cũng là secondary không?

### Bài 2 — Reposting một phần

Ca R701 có 36 triệu VND trên primary account 641701 tại CC-X. Hồ sơ xác nhận 9 triệu thuộc CC-Y, phần còn lại đúng ở CC-X. Hóa đơn, tài khoản, giá trị và các yếu tố nguồn khác đều đúng; chưa có correction hoặc downstream allocation.

Hãy tính dòng chuyển và số dư sau sửa, xác định account nên xuất hiện và nêu vì sao không cần thêm hóa đơn 9 triệu. Bằng chứng gì giúp tránh chuyển nhầm một dòng 9 triệu khác?

### Bài 3 — Distribution theo driver

Ca D702 chỉ có sender CC-S với 140 triệu điện và 60 triệu điện thoại, đều primary. Hai receiver R1, R2 chưa có số dư khác. Driver được duyệt là 900 và 600 đơn vị; thiết kế chuyển 100% nguồn, giữ account gốc, không có làm tròn hoặc luồng khác.

Tính tỷ lệ, giá trị từng tài khoản ở mỗi receiver, credit sender và số dư cuối phạm vi. Nếu receiver chỉ thấy một account assessment tổng hợp thì kết quả có đáp ứng yêu cầu giữ account gốc không?

### Bài 4 — Assessment có secondary nguồn

Ca A703 có sender với số dư đủ điều kiện 240 triệu VND, gồm 180 primary và 60 secondary từ luồng trước. Ba receiver nhận theo fixed portions 1:2:1; không có số dư khác. Thiết kế dùng assessment account hợp lệ và chuyển toàn bộ.

Tính giá trị từng receiver và sender residual. Receiver có bắt buộc nhận 45 primary cùng 15 secondary dưới hai account nguồn ở phần 60 của mình không? Có được kết luận công ty phát sinh thêm 240 triệu chi phí mua ngoài từ số dư sender này không?

### Bài 5 — PER, FUL và phần đã xử lý

Trong một mô hình settlement được xác nhận áp dụng cách xét kỳ như bài học, sender có 20 triệu VND từ kỳ trước chưa settled và 70 triệu kỳ hiện tại chưa settled. Không có số tiền đã settled, chi phí bị loại trừ, credit khác hoặc hạn chế receiver. Giả định quy trình và rule cho phép xử lý 100% phần thuộc phạm vi.

Để so sánh phương án, nếu chạy periodic chỉ xét chi phí kỳ hiện tại thì chuyển bao nhiêu và còn bao nhiêu? Nếu chạy full xét toàn bộ phần chưa xử lý đến kỳ hiện tại thì chuyển bao nhiêu? Hai phương án là lựa chọn thay thế cho bài tính; không chạy nối tiếp rồi cộng hai kết quả.

Vì sao không thể khẳng định mọi sender còn dư sau periodic đều lỗi?

### Bài 6 — Settlement sang tài sản và chi phí còn lại

Ca I704 có order đầu tư mang 360 triệu VND chi phí ban đầu. Phân loại được duyệt xác định 270 chuyển sang AuC, 90 tiếp tục là chi phí tại cost center. Cấu hình đã hỗ trợ đúng nguồn/receiver; xử lý đủ, không có thuế, tỷ giá hoặc depreciation. Khoản phải trả nguồn là 360, chưa có payment.

Tính số dư order sau xử lý, giá trị tăng asset, chi phí thuần còn lại từ tập nguồn và công nợ nguồn. Một người kết luận settlement làm giảm tiền ngân hàng 360 đã nhầm điều gì?

### Bài 7 — Tổng cân nhưng tỷ lệ sai

Ca A705 có 120 triệu VND nguồn hợp lệ. Thiết kế assessment R1 nhận 2 phần, R2 nhận 1 phần. Actual output có sender −120, R1 +60 và R2 +60, đúng assessment account. Không có số dư khác.

Tính kết quả mong đợi và chênh lệch mỗi receiver. Tổng thực tế có cân không? Những cấu hình và dữ liệu nào cần đọc để xác định nguyên nhân trước khi correction?

### Bài 8 — Đếm lặp và quyết định chạy lại

Một báo cáo ca A706 chọn đủ các dòng sau, đơn vị triệu VND:

- Primary source tại sender: +100.
- Assessment credit tại sender: −100.
- Assessment debit tại receiver: +100.

Người dùng cộng primary 100 với receiver debit 100 thành “chi phí công ty 200”, rồi vì sender report khác không hiển thị credit nên yêu cầu chạy actual lại.

Hãy tính tổng thuần đúng trong phạm vi ba dòng. Nêu lỗi báo cáo/diễn giải cần kiểm tra và danh sách thông tin tối thiểu trước khi cân nhắc rerun. Có thể suy ngay rằng rerun chắc chắn nhân đôi hoặc chắc chắn tự sửa an toàn không?

## 15. Đáp án để tự đối chiếu

### Đáp án bài 1

1. Xem reposting/correction account assignment bằng chức năng hỗ trợ phạm vi đó; cần đọc dòng nguồn, đối tượng đúng và reference. Không mở rộng kết luận sang lỗi nguồn khác.
2. Xem distribution trong phạm vi phù hợp; kiểm tra source accounts, cycle/segment, driver và dòng giữ từng original account.
3. Xem assessment/overhead allocation tương ứng; kiểm tra account/category, nguồn gồm loại nào và receiver rule.
4. Xem settlement; kiểm tra profile, rule, allocation/source structure liên quan và actual FI-AA result.
5. Sửa theo quy trình ứng dụng nguồn và các bước tích hợp. Reposting CO không sửa thuế hoặc nhà cung cấp của hóa đơn.
6. Không. Distribution rule là thành phần của settlement rule; phải đọc allocation structure để biết account kết quả.
7. Không. Điểm thu gom có thể là thiết kế chủ đích; periodic reposting không tự chứng minh lỗi nhập liệu.
8. Không. Phải xem activity allocation, activity type, quantity, unit, price và account thích hợp. Cùng là secondary không có nghĩa thay thế lẫn nhau.

### Đáp án bài 2

Reposting tác động −9 tại CC-X và +9 tại CC-Y, giữ primary account 641701 theo phạm vi ca.

```text
CC-X sau sửa = 36 − 9 = 27 triệu VND
CC-Y sau sửa = 9 triệu VND
Tổng = 27 + 9 = 36 triệu VND
```

Không cần tạo hóa đơn vì khoản 9 đã nằm trong 36 nguồn, chỉ chuyển trách nhiệm. Thêm hóa đơn có thể tạo thêm công nợ và chi phí. Cần tham chiếu đúng chứng từ/dòng nguồn, đối chiếu phần đã correction và hồ sơ xác nhận trách nhiệm; không chọn một số dư 9 bất kỳ chỉ vì trùng số tiền.

### Đáp án bài 3

```text
Tổng driver = 900 + 600 = 1.500
R1 = 60%; R2 = 40%

Điện:       R1 = 140 × 60% = 84; R2 = 56
Điện thoại: R1 = 60 × 60% = 36; R2 = 24
Tổng nhận:  R1 = 120; R2 = 80
```

Sender credit 140 trên account điện và 60 trên account điện thoại, cuối cùng còn 0. Hai receiver chịu 120 và 80; tổng cả ba đối tượng vẫn 200 triệu VND.

Receiver chỉ có một assessment account tổng hợp không đáp ứng yêu cầu giữ riêng original accounts của bài. Cần kiểm tra phương pháp và output, không chỉ kiểm tổng 120/80.

### Đáp án bài 4

Tổng fixed portions là 4; các receiver nhận 60, 120 và 60. Sender credit 240 và residual 0 theo dữ kiện.

Receiver có 60 dưới assessment account của thiết kế; không mặc định có hai dòng original accounts 45 và 15. Muốn phân tích thành phần nguồn, cần truy run/sender/source hoặc báo cáo phân tích được thiết kế cho nhu cầu đó.

240 là số dư đủ điều kiện trong phạm vi sender. Secondary 60 có nguồn/đối ứng upstream nên không được coi toàn bộ 240 là chi phí mua ngoài mới của công ty. Khi tính toàn công ty cần bao quát các dòng đối ứng có liên quan.

### Đáp án bài 5

Phương án periodic theo dữ kiện xét 70 của kỳ hiện tại, chuyển 70 và còn 20 kỳ trước. Phương án full xét toàn bộ phần chưa xử lý đến kỳ hiện tại, chuyển 20 + 70 = 90 và không còn phần phải xử lý trong tập dữ kiện.

Đây là hai phương án so sánh trên cùng trạng thái ban đầu. Không cộng 70 + 90 thành số settlement phải thực hiện. Nếu chạy thực tế nhiều lần, phải đọc phần đã xử lý và cơ chế của chức năng.

Residual sau periodic có thể là phần ngoài kỳ hoặc phần giữ lại được profile/rule cho phép. Chỉ kết luận lỗi khi so với phạm vi phải chuyển và log. Không tự nhập một bút toán để xóa 20 mà chưa biết xử lý đúng của kỳ trước.

### Đáp án bài 6

| Chỉ tiêu | Kết quả |
|---|---:|
| Order còn trong tập nguồn phải xử lý | 0 |
| Giá trị tăng AuC | 270 triệu VND |
| Chi phí thuần còn lại từ tập nguồn | 90 triệu VND |
| Khoản phải trả nguồn, chưa thanh toán | 360 triệu VND |

Settlement vốn hóa/kết chuyển không tự là payment. Dữ kiện không có bút toán tiền ra ngân hàng. Phải đối chiếu AuC và chứng từ FI liên quan, đồng thời giữ công nợ nguồn theo trạng thái thực tế.

Không cộng 360 nguồn với 270 asset và 90 cost center thành 720; phép cộng đó bỏ các dòng credit/offset. Theo dữ kiện đã duyệt, 360 được giải thích bởi 270 giá trị tài sản và 90 chi phí tiếp tục ghi nhận.

### Đáp án bài 7

```text
R1 mong đợi = 120 × 2/3 = 80
R2 mong đợi = 120 × 1/3 = 40

R1 thực tế − mong đợi = 60 − 80 = −20
R2 thực tế − mong đợi = 60 − 40 = +20

Tổng thực tế = −120 + 60 + 60 = 0
```

Kết quả cân nhưng không đạt tỷ lệ. Cần đọc đúng cycle/segment và hiệu lực, receiver rule, fixed portions hoặc driver thực tế, receiver scope, source scope và reference của actual run. Kiểm tra báo cáo có gộp run khác hoặc correction khác không. Chỉ khi xác định nguyên nhân mới lập phương án reversal/rerun theo chức năng và phụ thuộc downstream.

### Đáp án bài 8

Tổng thuần là:

```text
100 − 100 + 100 = 100 triệu VND
```

Kết luận 200 đã cộng source với debit receiver mà bỏ credit sender. Nếu sender report không thấy credit, cần kiểm tra account group có thiếu assessment account, kỳ/ledger/currency, loại dữ liệu, bộ lọc đối tượng và cách hiển thị dấu.

Trước rerun, tối thiểu phải biết lần trước là test hay actual, reference và chứng từ đã tạo, trạng thái run, nguồn/rule có thay đổi không, các bước downstream đã dùng kết quả chưa và cơ chế rerun/reversal của chức năng. Không suy ngay rerun chắc chắn nhân đôi hoặc chắc chắn tự an toàn; phải kiểm chứng hành vi theo phương pháp và release.

## 16. Những câu hỏi phải trả lời trước khi chọn và nghiệm thu

Một phương án xử lý đủ rõ cần trả lời được: đang sửa lỗi hay phân bổ theo thiết kế; sender là loại đối tượng nào; receiver cần giữ bản chất chi phí hay nhận dịch vụ tổng hợp; có vòng đời order/WBS và settlement rule không; có receiver ngoài CO không; và phép kiểm nào sẽ chứng minh kết quả đúng.

Khi nghiệm thu, phải đối chiếu cả nguồn, tài khoản, từng đối tượng và tổng thuần của đúng phạm vi. Tổng cân giúp phát hiện một số sai lệch, nhưng không chứng minh tỷ lệ, bản chất chi phí hoặc receiver đã đúng. Tính đúng phải được giải thích bằng mục đích nghiệp vụ và những dòng chứng từ thực sự được tạo.
