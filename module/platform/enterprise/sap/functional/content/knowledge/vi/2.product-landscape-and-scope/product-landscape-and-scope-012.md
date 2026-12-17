# Tạo hoặc chỉnh sửa chứng từ mẫu rồi lần theo document flow và trạng thái xử lý

Một chứng từ đã lưu chưa cho biết quy trình đã hoàn tất. Đơn bán có thể đã được tạo nhưng chưa giao hàng; chứng từ giao hàng có thể đã tồn tại nhưng chưa ghi nhận xuất kho; hóa đơn có thể đã có số nhưng chưa tạo được bút toán phải thu. Để xác nhận kết quả, SAP functional phải lần theo quan hệ chứng từ và đọc đúng trạng thái của từng bước.

Bài học sử dụng một chuỗi bán hàng từ tồn kho để thực hành: tạo đơn, sửa lượng trước khi xử lý tiếp, giao một phần, ghi nhận xuất kho, lập hóa đơn và kiểm tra kế toán. Mục tiêu là nối được thao tác trên màn hình với dữ liệu chủ, chứng từ logistics và bút toán tài chính. Cách làm này cũng áp dụng khi kiểm chứng mua hàng, sản xuất và kiểm soát chi phí, với các đối tượng cùng quy tắc tương ứng.

Các mã chứng từ, tổ chức và số liệu bên dưới là giả định học tập. Phải dùng ứng dụng, dữ liệu và tác vụ được cấp cho môi trường đào tạo; không xem nhãn trong bài là số chứng từ có sẵn hoặc định dạng bắt buộc của SAP.

## 1. Document flow cho biết điều gì?

Document flow là luồng liên kết giữa các chứng từ hoặc sự kiện của một quy trình. Trong một chuỗi bán hàng phù hợp, có thể lần từ đơn bán đến giao hàng, xuất kho, hóa đơn và chứng từ kế toán liên quan.

Tài liệu SAP mô tả khả năng xem chứng từ trước, chứng từ sau và trạng thái qua document flow trong bối cảnh bán hàng S/4HANA được hướng dẫn. Cần đọc đúng loại quy trình và phiên bản khi áp dụng. [Nguồn: SAP Learning — luồng chứng từ bán hàng](https://learning.sap.com/courses/discovering-retail-functions-and-business-processes-in-sap-s-4hana-retail/selling-to-customers-sales-order_fb704049-b43b-49c4-b17b-daf3fc42793f).

Một liên kết trong luồng giúp xác nhận quan hệ tham chiếu. Nó không tự chứng minh:

- Số lượng và đơn giá đúng đề bài.
- Hàng đã thực sự xuất kho.
- Hóa đơn đã ghi nhận kế toán thành công.
- Công nợ đã được thanh toán.
- Một trạng thái tổng thể bao phủ đúng mọi dòng và mọi nhánh.

Luồng có thể có nhiều nhánh. Một đơn bán giao nhiều lần hoặc một lần giao liên quan nhiều dòng hóa đơn không nên bị ép thành chuỗi một-một.

### Quan hệ nghiệp vụ và tham chiếu văn bản

Một số được gõ trong ô ghi chú không nhất thiết tạo liên kết chứng từ. Khi cần chứng từ đích dựa trên chứng từ nguồn, dùng chức năng tạo có tham chiếu mà quy trình cho phép, rồi kiểm tra quan hệ được lưu.

Không suy hai chứng từ liên quan chỉ vì chúng có cùng khách hàng, vật tư, ngày hoặc số tiền. Những thuộc tính đó có thể trùng giữa nhiều giao dịch.

## 2. Xác định đúng nền tảng trước khi làm

Bài thực hành chính giả định một quy trình bán hàng từ kho trên S/4HANA có các bước tách biệt: tạo outbound delivery, thực hiện yêu cầu kho và ghi nhận goods issue, sau đó lập hóa đơn bán có liên quan kế toán.

Không dùng nguyên thứ tự nút hoặc tên trạng thái này cho mọi sản phẩm. Chẳng hạn, tài liệu SAP Business One mô tả Relationship Map để xem quan hệ giữa các đối tượng, bao gồm chứng từ nguồn và đích. Đó là công cụ tương ứng cần khảo sát theo phiên bản và giao diện Business One, không phải bản sao của mọi màn hình document flow S/4HANA. [Nguồn: SAP Business One — Relationship Map, tài liệu phiên bản 9.3](https://help.sap.com/docs/SAP_BUSINESS_ONE/68a2e87fb29941b5bf959a184d9c6727/54691c56e833692de10000000a4450e5.html?version=9.3).

Một khác biệt cần lưu ý trong Business One: theo hướng dẫn về tồn kho thường xuyên, hóa đơn phải thu dựa trên delivery không tạo lại nghiệp vụ tồn kho; hóa đơn không dựa trên delivery có thể có cả tác động tồn kho và kế toán. Vì vậy, phải chọn đúng chứng từ nguồn khi quy trình đã có delivery. [Nguồn: SAP Business One 10.0 — A/R Invoice Based on a Delivery](https://help.sap.com/doc/b23e727e45434829a926e6ab06d4b69e/10.0/en-US/How_to_Set_Up_and_Manage_a_Perpetual_Inventory_System.pdf).

Trước bài học, xác nhận sản phẩm/edition, phiên bản, môi trường, client/tenant hoặc cơ sở dữ liệu công ty nếu áp dụng, tài khoản và tổ chức. Khi tài liệu lớp học dùng một giao diện cụ thể, làm theo đường dẫn phù hợp giao diện đó.

## 3. Chuẩn bị bộ dữ liệu và kỳ vọng

### 3.1. Dữ liệu mẫu

| Dữ kiện | Giá trị |
|---|---|
| Mã công ty | C100 |
| Phạm vi bán hàng | Tổ hợp bán hàng được lớp học cấp cho C100 |
| Nhà máy / kho xuất | P100 / K01 |
| Khách hàng / vật tư | KH01 / VT01 |
| Đơn vị / tiền tệ | Chiếc / VND |
| Tồn đầu cho tình huống | 20 chiếc |
| Giá trị tồn đầu | 2.000.000 VND |
| Giá vốn giả định | 100.000 VND/chiếc, giữ nguyên trong bài |
| Giá bán | 150.000 VND/chiếc |
| Lượng đơn bán ban đầu | 10 chiếc |
| Lượng sau chỉnh sửa | 12 chiếc |
| Lần giao đầu | 8 chiếc |
| Lần giao còn lại | 4 chiếc |

Các giả định giới hạn:

1. Đây là hàng tồn có định giá; dữ liệu chủ và tổ chức đủ điều kiện sử dụng.
2. Đơn bán ban đầu được phép sửa lượng trước khi có chứng từ sau. Việc đổi lượng không làm đổi giá bán trong tình huống.
3. Hệ thống cho phép giao một phần và hóa đơn được lập theo lượng đã xuất kho trong chuỗi được chọn.
4. Không có thuế, chiết khấu, phí vận chuyển, ngoại tệ, chênh lệch giá vốn, hàng trả lại hoặc điều chỉnh khác.
5. Không có đơn, giao dịch hoặc nhu cầu khác sử dụng bộ tồn mẫu; tồn khả dụng đủ đáp ứng bài.
6. Các điều kiện phê duyệt, tín dụng, chuẩn bị hàng và kỳ ghi sổ được đáp ứng theo thiết kế đào tạo.
7. Hóa đơn trong bài là hóa đơn bán cần ghi nhận kế toán, không phải chứng từ chỉ phục vụ thông tin.
8. Chưa có thu tiền. Bài kết thúc ở kiểm tra hóa đơn và công nợ, không mặc định hoàn tất thanh toán.

Không lấy giá vốn từ giá bán. Hai mức giá có mục đích khác nhau; 100.000 VND là căn cứ định giá giả định, còn 150.000 VND là giá thu khách hàng.

### 3.2. Nhãn để theo dõi

Dùng các nhãn SO01, DL01, GI01, INV01 và FI01 trong ghi chép. Sau khi hệ thống cấp số thật, thay nhãn bằng định danh thực tế, giữ cả số dòng cùng phạm vi cần thiết.

| Nhãn | Ý nghĩa |
|---|---|
| SO01/10 | Dòng đơn bán mẫu |
| DL01 | Lần giao đầu, 8 chiếc |
| GI01 | Chứng từ/sự kiện ghi nhận xuất kho liên quan DL01 |
| INV01 | Hóa đơn cho lần giao đầu |
| FI-GI01 | Bút toán giá trị xuất kho liên quan |
| FI-INV01 | Bút toán phải thu/doanh thu liên quan |

Không giả định các số này giống nhau hoặc quan hệ một-một trong mọi hệ thống. Các nhãn chỉ giúp phân biệt vai trò của chứng từ trong bài.

## 4. Bước 1 — Tạo đơn bán mẫu và kiểm tra bằng cách mở lại

Mở chức năng tạo đơn bán thuộc phạm vi đào tạo. Tên ứng dụng hoặc mã giao dịch do lớp học xác nhận.

Nhập các dữ liệu được giao:

- Loại đơn và phạm vi bán hàng của bài.
- Khách hàng KH01 và các vai trò đối tác cần thiết theo dữ liệu mẫu.
- VT01, lượng 10 chiếc và đơn vị chiếc.
- Nhà máy/kho hoặc dữ liệu giao hàng tương ứng khi chức năng yêu cầu.
- Giá bán 150.000 VND/chiếc, ngày yêu cầu và tham chiếu học viên.

Trước lưu, kiểm tra các dữ liệu hệ thống xác định hoặc sao chép từ dữ liệu chủ: đối tác, tổ chức, đơn vị, nguồn giao, ngày và giá. Nếu khác đề, xác định nguyên nhân thay vì sửa một trường khác để tổng tiền trông đúng.

Giá trị đơn ban đầu:

```text
10 × 150.000 = 1.500.000 VND.
```

Sau lưu:

1. Ghi số đơn và số dòng.
2. Mở lại bằng chức năng xem hoặc quản lý đơn.
3. Đối chiếu KH01, VT01, tổ chức, 10 chiếc và 1.500.000 VND.
4. Xem trạng thái cùng các thông báo thiếu dữ liệu hoặc chặn xử lý nếu có.
5. Mở document flow để xác nhận chưa có chứng từ giao hàng hoặc hóa đơn ngoài dự kiến.

Trong mô hình này, tạo đơn chưa làm giảm tồn thực tế và chưa tạo doanh thu/phải thu. Đơn có thể ảnh hưởng nhu cầu hoặc xác nhận khả năng đáp ứng theo thiết kế, nhưng không được dùng các chỉ tiêu đó thay cho số lượng tồn đã ghi sổ.

## 5. Bước 2 — Sửa lượng từ 10 thành 12 trước khi xử lý tiếp

Mở SO01 ở chế độ thay đổi được phép. Xác nhận đúng chứng từ học viên và chưa có chứng từ sau trước khi sửa.

Đổi lượng dòng 10 thành 12 chiếc. Kiểm tra lại:

- Lượng và đơn vị sau thay đổi.
- Giá bán có còn 150.000 VND/chiếc không.
- Ngày giao, lượng được xác nhận và khả năng đáp ứng theo thiết kế.
- Trạng thái, chặn hoặc yêu cầu phê duyệt lại nếu hệ thống có áp dụng.
- Những dòng khác không bị thay đổi ngoài phạm vi bài.

Giá trị mong đợi:

```text
12 × 150.000 = 1.800.000 VND.
```

Lưu và mở lại SO01 để xác nhận dữ liệu đã được ghi nhận. Nếu có chức năng lịch sử thay đổi phù hợp quyền, xem dấu vết lượng cũ/mới, người sửa và thời điểm; nếu không có, giữ bằng chứng trước/sau trong hồ sơ thực hành.

Không coi thao tác sửa thất bại là lỗi sản phẩm ngay. Chứng từ có thể bị khóa, không còn cho phép thay đổi ở trạng thái hiện tại hoặc quyền chưa đúng. Ghi thông báo cụ thể và xử lý theo điều kiện môi trường.

### Vì sao sửa ở thời điểm này?

Bài chọn sửa trước khi có chứng từ sau để quan sát thay đổi nguồn một cách rõ ràng. Khi đã có giao hàng, xuất kho hoặc hóa đơn, không mặc định sửa nguồn sẽ tự cập nhật mọi chứng từ sau hoặc làm lại bút toán đã ghi sổ. Phải đánh giá từng quan hệ và trạng thái trước khi chỉnh sửa.

## 6. Bước 3 — Tạo lần giao đầu 8 chiếc có tham chiếu SO01

Dùng chức năng tạo outbound delivery phù hợp quy trình, tham chiếu SO01/dòng 10 và chọn lượng 8 chiếc cho lần đầu.

Đối chiếu trước lưu:

- Đúng đơn bán và dòng nguồn.
- Đúng khách hàng/địa điểm giao theo dữ liệu mẫu.
- Đúng VT01, đơn vị, nhà máy và phạm vi kho.
- Lượng giao dự kiến là 8 chiếc.
- Các điều kiện kho bắt buộc có thể được thực hiện theo bài.

Sau lưu, ghi DL01 và mở lại document flow từ SO01. Phải tìm được quan hệ SO01/10 → DL01 cùng lượng liên quan ở mức chi tiết có thể kiểm tra.

**Tồn tại outbound delivery chưa đồng nghĩa đã ghi nhận goods issue.** Trong quy trình được chọn, cần kiểm tra trạng thái kho và trạng thái xuất kho riêng. Việc tạo chứng từ giao có thể làm thay đổi các chỉ tiêu giao hàng hoặc phân bổ liên quan, nhưng chưa được xem là tồn thực tế đã giảm nếu chưa có sự kiện ghi nhận xuất kho của bài.

Ở thời điểm này, theo giả định:

```text
Lượng đơn bán = 12 chiếc.
Lượng trên lần giao DL01 = 8 chiếc.
Lượng đã ghi nhận xuất kho = 0 chiếc.
Tồn thực tế theo sổ = 20 chiếc.
```

Không gọi chung mọi phần còn lại là “lượng mở”. Hãy nói rõ đang đo lượng chưa được đưa vào delivery, lượng chưa ghi nhận xuất kho hay lượng chưa được lập hóa đơn.

## 7. Bước 4 — Hoàn tất điều kiện kho và ghi nhận xuất kho

Thực hiện các bước lấy hàng/xác nhận kho mà môi trường đào tạo yêu cầu. Nếu có WMS hoặc ứng dụng kho riêng, chỉ làm theo phần được giao và kiểm tra kết quả quay về ERP.

Trước goods issue, xác nhận DL01 vẫn là 8 chiếc, đúng tổ chức, đúng ngày nghiệp vụ và các thuộc tính vật tư được bài yêu cầu. Sau ghi nhận thành công:

1. Ghi định danh chứng từ/sự kiện xuất kho GI01.
2. Kiểm tra trạng thái xuất kho của DL01.
3. Mở document flow và các chứng từ liên quan.
4. Kiểm tra lượng tồn thực tế và bút toán giá trị, nếu tài khoản học viên có quyền xem.

Kỳ vọng về lượng:

```text
Tồn sau lần xuất đầu = 20 - 8 = 12 chiếc.
Lượng còn phải xuất theo đơn = 12 - 8 = 4 chiếc.
```

Trong bài, “lượng còn phải xuất” được tính bằng lượng đơn đã thống nhất trừ lượng xuất ròng theo chuỗi. Chỉ tiêu này không nhất thiết có cùng tên hoặc công thức với mọi trạng thái giao hàng trên giao diện.

Kỳ vọng về giá trị:

```text
Giá vốn lần xuất đầu = 8 × 100.000 = 800.000 VND.
Giá trị tồn sau xuất = 2.000.000 - 800.000 = 1.200.000 VND.
```

| Tài khoản theo chức năng | Nợ | Có |
|---|---:|---:|
| Giá vốn hàng bán | 800.000 | — |
| Hàng tồn kho | — | 800.000 |

Số hiệu tài khoản, số dòng kế toán và chiều chi phí cụ thể cần được xác nhận theo thiết kế. Nếu môi trường tạo thêm chiều hoặc dòng phân tích, không chỉ cộng mọi dòng đang hiển thị mà phải hiểu đơn vị tiền, sổ và mức chi tiết.

Trong mô hình này, goods issue chưa tạo phải thu khách hàng hoặc doanh thu. Đó là tác động được kiểm tra ở bước hóa đơn tiếp theo.

## 8. Bước 5 — Lập hóa đơn có tham chiếu và xác nhận kế toán

Dùng chức năng lập hóa đơn phù hợp quy trình, chọn đúng nguồn DL01 hoặc đối tượng đủ điều kiện mà môi trường sử dụng. Kiểm tra dòng kết quả vẫn nối đến SO01/10 và lượng đã xuất tương ứng.

Đầu vào và kỳ vọng:

```text
Lượng hóa đơn đầu = 8 chiếc.
Giá bán = 150.000 VND/chiếc.
Giá trị hóa đơn = 8 × 150.000 = 1.200.000 VND.
```

Sau tạo INV01, kiểm tra riêng trạng thái ghi nhận kế toán. Tài liệu SAP mô tả hóa đơn bán có thể cần chuyển sang kế toán và có thông báo lỗi nếu chưa tạo được journal entry. Vì vậy, có số hóa đơn chưa đủ để xác nhận phải thu đã được ghi nhận. [Nguồn: SAP — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).

Với hóa đơn liên quan kế toán của bài, bằng chứng mong đợi là có liên kết và bút toán:

| Tài khoản theo chức năng | Nợ | Có |
|---|---:|---:|
| Phải thu KH01 | 1.200.000 | — |
| Doanh thu bán hàng | — | 1.200.000 |

Tồn vẫn là 12 chiếc sau bước hóa đơn vì lượng 8 chiếc đã được ghi nhận xuất kho trước đó trong chuỗi này. Nếu tồn lại giảm thêm 8 chiếc, cần kiểm tra loại nghiệp vụ, tham chiếu hoặc giao dịch phát sinh ngoài dự kiến.

Không suy mọi trạng thái “Completed” đều có nghĩa đã tạo bút toán. Tài liệu một số ứng dụng hóa đơn của SAP phân biệt trường hợp hoàn tất do không liên quan kế toán với hoàn tất do đã tạo journal entry. Hãy đọc đúng ý nghĩa trạng thái của loại chứng từ đang dùng. [Nguồn: SAP — trạng thái trong Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?locale=en-US).

Trong bài chưa thu tiền nên khoản phải thu vẫn còn mở theo giả định. Trạng thái hóa đơn đã ghi sổ không đồng nghĩa đã thanh toán.

## 9. Đọc document flow từ gốc và từ nhánh

Một sơ đồ kỳ vọng sau hóa đơn đầu:

```mermaid
flowchart LR
    S[SO01 dòng 10 - 12 chiếc] --> D[DL01 - 8 chiếc]
    D --> G[GI01 - đã ghi nhận xuất kho]
    G --> FG[FI-GI01 - giá vốn và hàng tồn]
    D --> I[INV01 - 8 chiếc]
    I --> FI[FI-INV01 - phải thu và doanh thu]
    S --> O[Phần còn phải thực hiện - 4 chiếc]
```

Hộp “phần còn phải thực hiện” chỉ là ghi chú phân tích, không phải một chứng từ tự được tạo trong hệ thống. Quan hệ hiển thị giữa chứng từ xuất kho và kế toán có thể khác cách trình bày của hình; cần dùng liên kết nguồn thực tế.

### 9.1. Từ SO01 đi xuống

- Xác nhận DL01 thực sự xuất phát từ dòng 10.
- Mở DL01 và kiểm tra lượng, ngày, trạng thái xuất kho.
- Tìm INV01 ở nhánh tương ứng.
- Mở kế toán liên quan, đối chiếu số tiền và mã công ty.
- Ghi rõ phần 4 chiếc còn lại chưa được xuất/lập hóa đơn.

### 9.2. Từ INV01 đi ngược

- Tìm nguồn của dòng hóa đơn.
- Kiểm tra nó dẫn về đúng DL01 và SO01/10.
- Kiểm tra khách hàng, vật tư, lượng và giá trên từng phần liên quan.
- Tìm journal entry thực tế và đối chiếu 1.200.000 VND.

Hai chiều truy vết giúp phát hiện trường hợp chứng từ được tạo độc lập rồi gõ số nguồn vào ghi chú. Khi quan hệ nguồn không được lưu đúng, hình có thể thiếu nhánh dù số tiền nhìn có vẻ khớp.

### 9.3. Giữ đúng mức dòng

Một đơn có thể có nhiều vật tư hoặc nhiều lần giao. Trạng thái đầu chứng từ có thể tổng hợp nhiều dòng khác nhau. Khi điều tra một lượng hoặc giá trị, xuống dòng cần kiểm tra trước khi kết luận toàn bộ đơn đã hoàn tất hoặc chưa hoàn tất.

Không cộng lượng đơn 12, lượng giao 8 và lượng hóa đơn 8 thành 28 chiếc. Chúng thể hiện các giai đoạn của cùng nhu cầu, không phải ba lượng bán độc lập.

## 10. Dùng bảng trạng thái để giải thích tiến trình

Tên và mã trạng thái thực tế phụ thuộc ứng dụng, loại chứng từ và cấu hình. Bảng sau mô tả **ý nghĩa cần kiểm chứng**, không ấn định nhãn hiển thị.

| Mốc | Lượng đơn | Xuất kho lũy kế | Hóa đơn lũy kế đã ghi sổ | Tồn thực tế | Phải thu từ chuỗi |
|---|---:|---:|---:|---:|---:|
| Trước tạo đơn | — | 0 | 0 | 20 | 0 |
| Tạo SO01 | 10 | 0 | 0 | 20 | 0 |
| Sửa SO01 | 12 | 0 | 0 | 20 | 0 |
| Tạo DL01, chưa goods issue | 12 | 0 | 0 | 20 | 0 |
| Ghi nhận xuất 8 | 12 | 8 | 0 | 12 | 0 |
| Ghi sổ hóa đơn 8 | 12 | 8 | 8 | 12 | Nợ 1.200.000 |

Sau mốc cuối, lần giao đầu có thể đã hoàn tất các bước được giao, trong khi đơn gốc còn 4 chiếc. Đây là kết quả phù hợp giả định giao một phần, không phải trạng thái mâu thuẫn.

Với công nợ, cần phân biệt “đã ghi sổ hóa đơn” và “đã bù trừ/thu tiền”. Chỉ tiêu sau chưa thuộc phần thao tác hiện tại.

## 11. Hoàn tất phần 4 chiếc còn lại nếu bài giao tiếp

Phần này là bước tiếp nối trong cùng bộ dữ liệu, không phải một ca độc lập. Chỉ thực hiện khi lớp học giao hoàn tất chuỗi.

Tạo lần giao DL02 tham chiếu phần còn lại SO01/10, thực hiện xuất kho 4 chiếc và lập hóa đơn INV02 cho 4 chiếc cùng giá. Kiểm tra các liên kết và kế toán như lần đầu.

```text
Giá vốn lần hai = 4 × 100.000 = 400.000 VND.
Doanh thu/phải thu lần hai = 4 × 150.000 = 600.000 VND.

Tổng xuất = 8 + 4 = 12 chiếc.
Tổng hóa đơn = 8 + 4 = 12 chiếc.
Tồn cuối = 20 - 12 = 8 chiếc.
Giá trị tồn cuối = 8 × 100.000 = 800.000 VND.
Tổng giá vốn = 1.200.000 VND.
Tổng doanh thu = 1.800.000 VND.
Tổng phải thu chưa thanh toán = Nợ 1.800.000 VND.
```

Chênh lệch doanh thu và giá vốn trong mô hình giản lược là 600.000 VND, chưa trừ các chi phí khác. Không gọi số này là lợi nhuận ròng của doanh nghiệp.

Document flow lúc này có hai nhánh giao hàng/hóa đơn. Đối chiếu tổng sau khi xác nhận mỗi nhánh chỉ được tính một lần. Không nối hai danh sách chi tiết theo đơn gốc rồi cộng trực tiếp nếu phép nối làm nhân bản dòng.

## 12. Chỉnh sửa sau khi đã có chứng từ sau

Nếu cần sửa SO01 sau khi đã xuất 8 chiếc, phải xác định trường cần sửa và ảnh hưởng của nó trước.

| Yêu cầu sửa | Điều cần kiểm tra |
|---|---|
| Giảm lượng đơn | Có thấp hơn lượng đã thực hiện không? Phần còn lại và các nhánh thay đổi thế nào? |
| Đổi giá | Có áp dụng cho lượng chưa lập hóa đơn hay cần chứng từ điều chỉnh riêng? |
| Đổi khách hàng/địa điểm | Trạng thái và chứng từ sau có cho phép không? Có ảnh hưởng kế toán hoặc giao nhận không? |
| Sửa lượng đã xuất | Có cần nghiệp vụ đảo/điều chỉnh được phép không? Thứ tự phụ thuộc nào cần xử lý? |
| Hủy hóa đơn | Chứng từ hủy, bút toán và trạng thái lập hóa đơn lại được xử lý thế nào? |

Không mặc định sửa đơn nguồn sẽ viết lại lịch sử xuất kho hoặc bút toán đã ghi sổ. Nếu có bước hủy/đảo, giữ cả chứng từ gốc, chứng từ điều chỉnh và quan hệ giữa chúng.

Một nhánh thực hành hủy nên dùng bộ dữ liệu riêng hoặc được giảng viên chỉ rõ thứ tự. Không hủy chứng từ của chuỗi chính chỉ để làm trạng thái tổng thể trông sạch hơn.

## 13. Các lỗi cần nhận diện khi lần theo luồng

| Hiện tượng | Câu hỏi kiểm tra |
|---|---|
| Lưu xong nhưng không tìm thấy chứng từ | Có đúng môi trường, phạm vi lọc, số chứng từ và trạng thái không? |
| Có delivery nhưng tồn chưa giảm | Đã có goods issue trong quy trình được chọn chưa? |
| Có hóa đơn nhưng chưa có phải thu | Chứng từ có liên quan kế toán không; trạng thái chuyển kế toán và thông báo lỗi là gì? |
| Đơn vẫn chưa hoàn tất sau lần giao đầu | Có còn lượng hoặc dòng chưa thực hiện không? |
| Hóa đơn không xuất hiện trong nhánh mong đợi | Có dùng đúng chức năng tạo tham chiếu và đúng dòng nguồn không? |
| Tồn giảm hai lần | Có giao dịch tạo độc lập, gửi lại sự kiện hoặc dùng sai nguồn không? |
| Tổng trên báo cáo gấp đôi | Có cộng các giai đoạn hoặc nhân bản dòng khi nối quan hệ một-nhiều không? |
| Mất kết nối lúc ghi sổ | Giao dịch đã hoàn tất chưa? Kiểm tra trạng thái trước khi làm lại |

Nếu một liên kết không hiển thị, chưa kết luận dữ liệu mất. Có thể màn hình đang gộp/ẩn nhánh, quyền xem hạn chế, kiểu liên kết hiển thị ở nơi khác hoặc chứng từ được tạo theo đường đi khác. Dùng khóa và quan hệ thực tế để kiểm tra.

Không suy rằng tất cả bút toán giá vốn hoặc công nợ đều xuất hiện trên một màn hình document flow. Có thể cần mở chứng từ logistics hoặc hóa đơn để đến phần kế toán phù hợp.

## 14. Hồ sơ bằng chứng sau thực hành

Một hồ sơ ngắn nên đủ để người khác tái kiểm tra:

```text
Môi trường/ngữ cảnh dữ liệu:
Người học và thời điểm:
Bộ dữ liệu, tổ chức và giả định:
SO01/dòng thực tế:
Thay đổi đã thực hiện: 10 → 12 chiếc trước chứng từ sau.
DL01/GI01 và lượng:
INV01, trạng thái kế toán và chứng từ kế toán:
Tồn, giá trị, giá vốn, doanh thu và phải thu sau mỗi mốc:
Phần còn lại:
Sai lệch/điểm chưa xác nhận:
```

Giữ định danh đầy đủ theo hệ thống, bao gồm mã công ty, năm, số dòng hoặc khóa khác khi cần. Ảnh sơ đồ tổng thể giúp nhìn luồng; thông tin chi tiết và bút toán giúp chứng minh kết quả.

Nếu tài khoản học viên không được xem kế toán, ghi đúng giới hạn và dùng bằng chứng được giảng viên/người có quyền cung cấp. Không đánh dấu tự kiểm chứng toàn bộ kế toán chỉ từ thông báo lưu hóa đơn.

## 15. Bài tập tự đối chiếu

Dùng một bộ dữ liệu độc lập với SO01:

- Tồn đầu 30 chiếc, giá vốn cố định giả định 80.000 VND/chiếc.
- Tạo đơn bán 15 chiếc, giá bán 120.000 VND/chiếc.
- Trước chứng từ sau, sửa lượng đơn thành 18 chiếc, giữ giá.
- Tạo lần giao 10 chiếc; sau đó ghi nhận xuất 10 chiếc và lập hóa đơn 10 chiếc đã ghi nhận kế toán.
- Không thuế, phí, ngoại tệ, điều chỉnh hoặc nghiệp vụ khác; chưa thu tiền.

Hãy trả lời trước khi xem đáp án:

1. Giá trị đơn trước và sau sửa là bao nhiêu?
2. Tồn có giảm ngay khi tạo outbound delivery chưa goods issue trong quy trình này không?
3. Sau goods issue và hóa đơn, tồn, giá vốn, doanh thu, phải thu là bao nhiêu?
4. Còn bao nhiêu chiếc cần thực hiện theo đơn? Vì sao đơn chưa hoàn tất dù lần giao đầu đã xử lý xong?
5. Có hóa đơn 10 chiếc nhưng không tìm thấy bút toán, cần kiểm tra gì?

### Tự đối chiếu

```text
Giá trị đơn ban đầu = 15 × 120.000 = 1.800.000 VND.
Giá trị đơn sau sửa = 18 × 120.000 = 2.160.000 VND.

Sau tạo outbound delivery chưa goods issue:
Tồn thực tế vẫn là 30 chiếc trong quy trình giả định.

Sau xuất 10 chiếc:
Tồn = 30 - 10 = 20 chiếc.
Giá trị tồn = 20 × 80.000 = 1.600.000 VND.
Giá vốn = 10 × 80.000 = 800.000 VND.

Sau hóa đơn 10 chiếc:
Doanh thu = 10 × 120.000 = 1.200.000 VND.
Phải thu chưa thanh toán = Nợ 1.200.000 VND.
Lượng còn phải xuất = 18 - 10 = 8 chiếc.
```

Đơn còn 8 chiếc chưa được thực hiện, nên kết quả một phần là phù hợp. Không sửa lượng đơn về 10 chỉ để trạng thái hết mở nếu nhu cầu khách hàng vẫn là 18.

Nếu chưa tìm thấy bút toán hóa đơn, kiểm tra loại chứng từ có liên quan kế toán không, trạng thái chuyển kế toán, thông báo lỗi, quyền và nơi hiển thị liên kết. Trong tình huống này hóa đơn được giả định phải ghi nhận phải thu; cần bằng chứng journal entry trước khi kết luận bước kế toán đã hoàn tất.

## 16. Tiêu chí hoàn tất bài thực hành

Bạn cần tạo hoặc sửa được đúng chứng từ mẫu, mở lại để xác nhận dữ liệu, rồi đi từ nguồn đến các chứng từ sau và ngược về nguồn. Ở mỗi mốc, giải thích được trạng thái đang nói về bước nào, lượng nào đã thực hiện và tác động giá trị nào đã ghi nhận.

Khi số lượng, giá trị, quan hệ tham chiếu và trạng thái cùng khớp, document flow trở thành bằng chứng của một quy trình đã được kiểm chứng. Nếu một phần không khớp, chính các điểm nối này giúp functional xác định nên kiểm tra dữ liệu chủ, chứng từ vận hành, bước xử lý hay kế toán liên quan.