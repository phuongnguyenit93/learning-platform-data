# Phân biệt cấu hình phụ thuộc client, cấu hình xuyên client và dữ liệu chủ

Một thay đổi được thực hiện khi đăng nhập client 100 không nhất thiết chỉ ảnh hưởng client 100. Ngược lại, dữ liệu chủ có tính dùng chung trong nhiều phân hệ không có nghĩa nó tự xuất hiện ở mọi client. Nhầm hai điều này có thể làm kiểm thử sai phạm vi, chuyển thiếu dữ liệu hoặc thay đổi một thiết lập đang được nhiều nhóm dùng chung.

SAP functional cần trả lời hai câu hỏi riêng: **đối tượng có vai trò nghiệp vụ gì** và **dữ liệu của nó có hiệu lực ở phạm vi nào**. Sau đó mới xác định cách quản lý thay đổi, đưa sang môi trường khác và kiểm chứng bằng giao dịch.

Bài học dùng khái niệm client trong hệ thống SAP dựa trên AS ABAP, với ví dụ S/4HANA phù hợp mô hình này. Không đồng nhất client với công ty, người dùng, máy trạm, tenant bất kỳ hoặc cơ sở dữ liệu công ty của SAP Business One. Khi làm trên cloud hoặc sản phẩm khác, phải xác nhận thuật ngữ và cơ chế cấu hình thực tế của môi trường.

## 1. Hai trục phân loại cần được đọc độc lập

“Cấu hình”, “dữ liệu chủ” và “xuyên client” không phải ba loại ngang hàng trên cùng một trục.

| Trục | Câu hỏi | Ví dụ phân loại |
|---|---|---|
| Vai trò của dữ liệu/đối tượng | Nó dùng để thiết lập quy tắc, mô tả đối tượng hay ghi nhận sự kiện? | Customizing, dữ liệu chủ, dữ liệu giao dịch, repository object |
| Phạm vi client | Mỗi client có bản dữ liệu riêng hay dùng chung trong một hệ thống? | Client-dependent và client-independent/cross-client |
| Phạm vi tổ chức nghiệp vụ | Thuộc tính áp dụng cho phần chung, công ty, plant, kênh bán hay phạm vi khác? | Dữ liệu vật tư theo plant, BP theo company code |
| Cơ chế triển khai | Đưa đối tượng hoặc dữ liệu sang nơi khác bằng cách nào? | Transport, phân phối, di chuyển dữ liệu, thiết lập tại đích |

Một material master có thể dùng chung cho mua hàng, kho, kế toán và sản xuất **trong client**, đồng thời có thuộc tính khác theo plant. Việc dùng chung liên phân hệ không biến nó thành cross-client.

SAP mô tả hệ thống AS ABAP có dữ liệu chủ/giao dịch phụ thuộc client, Customizing phụ thuộc client, Customizing xuyên client và repository object xuyên client. Đây là nền tảng để phân biệt phạm vi, thay vì suy từ tên màn hình. [Nguồn: SAP Learning — Data Structure of an AS ABAP Based SAP System](https://learning.sap.com/courses/technical-implementation-and-operation-i-of-sap-s-4hana-and-sap-business-suite/describing-the-data-structure-of-an-as-abap-based-sap-system).

## 2. Client là ngữ cảnh dữ liệu trong một hệ thống

Trong mô hình đang xét, client có môi trường dữ liệu nghiệp vụ và người dùng riêng. Dữ liệu ứng dụng được kiểm tra với cấu hình có hiệu lực của client đó và những thiết lập dùng chung của hệ thống.

Ví dụ minh họa:

```mermaid
flowchart TD
    SYS[Hệ thống DEV] --> A[Client 100]
    SYS --> B[Client 200]
    SYS --> X[Cấu hình xuyên client và repository dùng chung trong DEV]
    A --> AC[Customizing riêng client 100]
    A --> AM[Dữ liệu chủ và giao dịch client 100]
    B --> BC[Customizing riêng client 200]
    B --> BM[Dữ liệu chủ và giao dịch client 200]
```

Hai client cùng DEV có thể có cùng mã C100 hoặc VT01 nhưng dữ liệu riêng. Không nối giao dịch giữa chúng chỉ vì mã hiển thị giống nhau.

Một client cũng có thể chứa nhiều company code. Vì vậy, “client 100” không có nghĩa “company code 1000”, và thay company code trên chứng từ không phải chuyển client.

### Xuyên client không có nghĩa xuyên mọi hệ thống

Một thiết lập cross-client tại DEV có phạm vi dùng chung trong DEV theo cơ chế của đối tượng đó. Nó không tự đổi QAS hoặc PRD. Muốn sang hệ thống khác cần phương án triển khai phù hợp cùng bằng chứng tại đích.

Nếu có đồng bộ tự động giữa các hệ thống, đó là cơ chế bổ sung phải được biết và quản lý. Không dùng từ cross-client để giải thích một sự thay đổi xuyên hệ thống chưa được kiểm tra.

## 3. Cấu hình phụ thuộc client

Client-dependent Customizing thiết lập quy tắc hoặc cấu trúc theo client. Các client có thể duy trì giá trị khác nhau cho cùng một khóa nghiệp vụ.

Những ví dụ thường gặp ở mức khái niệm gồm cấu trúc công ty/plant và nhiều quan hệ, tham số quy trình. Tuy nhiên, khi cần thay đổi một activity cụ thể, phải xác nhận phân loại của chính đối tượng và những phần phụ thuộc, không suy toàn bộ nhóm chức năng có cùng phạm vi.

Ví dụ giả định:

```text
DEV / client 100:
  Tổ hợp xác định R01 → giá trị A.

DEV / client 200:
  Tổ hợp xác định R01 → giá trị B.
```

Thay R01 từ A thành C trong client 100 không tự cập nhật bản dữ liệu phụ thuộc client ở client 200. Nếu client 200 cũng đổi, cần kiểm tra cơ chế copy/transport/triển khai hoặc thao tác khác đã diễn ra, thay vì kết luận dữ liệu đó vốn xuyên client.

### 3.1. Dữ liệu riêng nhưng vẫn có phụ thuộc dùng chung

Một quy tắc phụ thuộc client có thể tham chiếu lịch hoặc thành phần khác dùng chung. Vì vậy, “không thay dữ liệu client 200” chưa chứng minh hành vi client 200 không đổi nếu một thành phần xuyên client được sửa.

Phải đánh giá cả bản ghi thay đổi và đường sử dụng của nó. Phạm vi lưu trữ là một lớp; phạm vi ảnh hưởng nghiệp vụ có thể rộng hơn qua các quan hệ.

### 3.2. Có mã ở client này chưa chứng minh có ở client khác

Khi một giao dịch tại client 200 báo thiếu quan hệ tổ chức, ảnh cấu hình client 100 chưa đủ. Cần xem chính client 200 hoặc bằng chứng triển khai đúng đích.

Tương tự, import thành công một request cần được đọc cùng client đích, nội dung và khóa đối tượng. “Đã chuyển lên QAS” chưa xác định QAS client nào đã nhận đúng dữ liệu cần kiểm.

## 4. Cấu hình xuyên client

Client-independent hay cross-client Customizing có dữ liệu dùng chung cho các client trong cùng hệ thống. Người thay đổi có thể đăng nhập một client, nhưng phạm vi của đối tượng không bị giới hạn bởi nơi đăng nhập đó.

Tài liệu SAP nêu lịch và một số thiết lập hệ thống là ví dụ có tính dùng chung trong cấu trúc AS ABAP. Khi làm việc thực tế, xác nhận đúng thành phần lịch/thiết lập và cách ứng dụng sử dụng nó. Không xem mọi đối tượng có chữ “calendar” hoặc “system” đều có cùng cơ chế. [Nguồn: SAP Learning — cấu trúc dữ liệu AS ABAP](https://learning.sap.com/courses/technical-implementation-and-operation-i-of-sap-s-4hana-and-sap-business-suite/describing-the-data-structure-of-an-as-abap-based-sap-system).

### 4.1. Ví dụ tác động qua một lịch dùng chung

Giả sử CAL-A là một định nghĩa lịch được xác nhận là xuyên client trong DEV. Cả quy trình ở client 100 và client 200 đều tham chiếu CAL-A.

Nếu cập nhật một ngày làm việc của CAL-A:

- Hai client dùng cùng định nghĩa mới trong DEV theo cơ chế của đối tượng.
- Các phép xác định ngày mới có thể thay đổi ở cả hai nơi sử dụng.
- Chứng từ đã lưu không nhất thiết tự được tính lại; cần kiểm tra thời điểm/cơ chế xác định lại.
- QAS/PRD chưa được kết luận thay đổi nếu chưa có triển khai tương ứng.

Không lấy việc ngày trên một đơn cũ chưa đổi làm bằng chứng lịch không xuyên client. Đơn có thể đang giữ kết quả đã tính trước đó.

### 4.2. Cross-client Customizing khác repository object

Repository object gồm những đối tượng phát triển như cấu trúc hoặc chương trình theo mô hình của hệ thống. Chúng thường dùng chung giữa các client, nhưng không vì thế mà mọi đối tượng xuyên client đều là Customizing nghiệp vụ.

Một hoạt động cấu hình cũng có thể tạo hoặc tham chiếu repository object. Vì vậy, gói thay đổi có thể chứa nhiều loại đối tượng và cần quản lý phụ thuộc. Không đánh giá phạm vi chỉ từ việc người thao tác là functional hay developer.

### 4.3. Chạy trong client nào không quyết định phạm vi

Hai câu sau không tương đương:

```text
“Tôi thực hiện khi đăng nhập client 100.”
“Thay đổi chỉ áp dụng client 100.”
```

Câu đầu mô tả phiên làm việc; câu sau cần bằng chứng phân loại đối tượng. Hệ thống cho phép sửa từ client 100 cũng chưa xác nhận thay đổi đó thuộc phạm vi bài thực hành hoặc đã được đánh giá đủ.

## 5. Dữ liệu chủ: dùng lặp lại nhưng vẫn có phạm vi

Dữ liệu chủ mô tả các đối tượng dùng trong nhiều giao dịch: vật tư, BP/nhà cung cấp/khách hàng, tài khoản hoặc đối tượng chi phí theo thiết kế, BOM, routing và work center.

Trong mô hình AS ABAP đang xét, dữ liệu chủ ứng dụng thuộc ngữ cảnh client, đồng thời có phân lớp tổ chức bên trong. Một đối tượng có thể gồm nhiều phần:

```text
VT01 trong client 100
→ dữ liệu chung
→ dữ liệu plant P100
→ dữ liệu plant P200
→ dữ liệu bán S100/10
→ dữ liệu định giá theo phạm vi áp dụng.
```

Thay một thuộc tính chung có thể ảnh hưởng nhiều plant trong cùng client; thay một thuộc tính P100 có thể giới hạn tại phạm vi P100 theo ý nghĩa của trường. Cả hai vẫn khác với cross-client Customizing.

### 5.1. Ví dụ BP theo company code và purchasing organization

BP01 có dữ liệu chung ở client 100, dữ liệu kế toán tại C100 và mua hàng tại O100. Nếu cần C200/O200, phải xác nhận phần mở rộng và các điều kiện liên quan.

Có BP01 tại client 100 không chứng minh tồn tại cùng đối tượng tại client 200. Nếu được phân phối sang, cần key mapping, phạm vi và trạng thái xử lý đích theo thiết kế.

### 5.2. Tồn tại không có nghĩa đủ dùng

Có mã VT01 chưa chứng minh đủ dữ liệu mua, bán, kế toán và sản xuất. Có cấu hình plant P100 cũng không tự tạo dữ liệu vật tư tại P100.

Một bài kiểm thử cấu hình có thể thất bại vì dữ liệu chủ chưa được chuẩn bị, dù cấu hình đã chuyển đúng. Phải phân loại phần thiếu trước khi gửi lại transport.

## 6. Bảng so sánh để quyết định cách làm

| Tiêu chí | Cấu hình phụ thuộc client | Cấu hình xuyên client | Dữ liệu chủ trong mô hình bài |
|---|---|---|---|
| Mục đích | Quy tắc/cấu trúc theo client | Thiết lập dùng chung cấp hệ thống | Mô tả đối tượng nghiệp vụ |
| Phạm vi lưu trữ sử dụng | Bản dữ liệu theo client | Dùng chung giữa client cùng hệ thống | Theo client, có thể chia theo tổ chức |
| Có thể khác giữa hai client cùng hệ thống? | Có | Không có bản riêng theo client cho cùng đối tượng dùng chung | Có |
| Ai cần xác nhận nghiệp vụ? | Chủ quy trình và functional liên quan | Các bên sử dụng thiết lập dùng chung cùng người quản trị phù hợp | Chủ dữ liệu và các nhóm thuộc tính |
| Đưa sang môi trường khác | Cơ chế cấu hình phù hợp đối tượng/landscape | Cơ chế triển khai cấp đối tượng/hệ thống phù hợp | Tạo, migration, phân phối hoặc công cụ dữ liệu chủ được hỗ trợ |
| Kiểm chứng | Giá trị đúng tại client đích và giao dịch | Đối tượng đúng tại hệ thống đích và ảnh hưởng các nơi dùng | Nội dung, tổ chức, trạng thái cùng giao dịch sử dụng |

Không dùng bảng như luật tuyệt đối về từng file/bảng kỹ thuật. Một đối tượng ứng dụng có thể có thành phần cấu hình, dữ liệu chủ và repository liên quan. Khi triển khai, phải xem đúng object cùng documentation và nội dung gói.

## 7. Nhận diện bằng công cụ và bằng chứng

### 7.1. Documentation và thông tin IMG

Trong môi trường hỗ trợ IMG, mở đúng activity, đọc documentation và thông tin kỹ thuật được cung cấp. SAP mô tả khả năng xem client dependence trong SAP Reference IMG qua nhóm Additional Information/Technical Data tương ứng giao diện. [Nguồn: SAP Learning — Customizing and Customizing Projects](https://learning.sap.com/courses/technical-implementation-and-operation-ii-of-sap-s-4hana-and-sap-business-suite/customizing-and-customizing-projects-1).

Ghi:

- Activity và đối tượng thực tế.
- Phân loại client dependence.
- Phạm vi tổ chức của bản ghi.
- Thành phần phát sinh hoặc phụ thuộc nếu có.
- Cơ chế ghi nhận/chuyển thay đổi theo môi trường.

Tên activity, nơi nằm trong cây IMG hoặc số người dùng chung không đủ để kết luận phạm vi.

### 7.2. Thông tin đối tượng/kỹ thuật khi cần

Trường client trong cấu trúc lưu trữ có thể là bằng chứng kỹ thuật hỗ trợ nhận diện dữ liệu phụ thuộc client. Tuy nhiên, functional không nên chỉ nhìn một bảng rồi suy phạm vi toàn bộ activity.

Một view hoặc ứng dụng có thể đọc nhiều đối tượng; quy tắc xử lý còn có thành phần khác. Nếu cần phân tích kỹ thuật, phối hợp người phụ trách để xác nhận object, khóa, loại dữ liệu và hành vi, sử dụng công cụ xem được phép.

Không sửa trực tiếp bảng để kiểm tra giả thuyết. Cũng không tự đổi thuộc tính kỹ thuật nhằm làm một đối tượng thành client-dependent.

### 7.3. Nội dung transport là bằng chứng bổ sung

Xem đúng request/task, object và khóa để biết phần nào được ghi nhận. Đừng kết luận chỉ từ tiêu đề request hoặc tên người tạo.

Một request có tên “Cấu hình vật tư” có thể chứa thiết lập loại vật tư; nó không tự chứa toàn bộ material master. Muốn biết, phải đọc object list và cơ chế triển khai thực tế.

## 8. Cơ chế chuyển môi trường: hiểu nguyên tắc và ngoại lệ

Trong CTS truyền thống, Customizing request thường dùng cho cấu hình phụ thuộc client; Workbench request dùng cho repository và các thiết lập xuyên client. Tài liệu SAP cũng mô tả Workbench request có thể chứa một số đối tượng Customizing phụ thuộc client. Vì vậy, loại request là đầu mối, không phải phép phân loại tuyệt đối cho mọi dòng bên trong. [Nguồn: SAP Help — Change Requests](https://help.sap.com/saphelp_em92/helpdata/en/57/38e1824eb711d182bf0000e829fbfe/content.htm?no_cache=true).

| Việc cần triển khai | Cần xác nhận |
|---|---|
| Cấu hình phụ thuộc client | Nguồn, client đích, khóa, thứ tự phụ thuộc và cách ghi nhận |
| Cấu hình xuyên client/repository | Hệ thống đích và ảnh hưởng các client cùng hệ thống |
| Dữ liệu chủ | Công cụ tạo/phân phối/migration, ánh xạ tổ chức, hiệu lực và kiểm trùng |
| Dữ liệu giao dịch thử | Phương án chuẩn bị dữ liệu riêng; không suy có trong request cấu hình |
| Dữ liệu/thiết lập cần làm tại đích | Trách nhiệm, trình tự và bằng chứng sau triển khai |

Dữ liệu chủ không mặc định được đưa sang bằng request cấu hình thông thường. Có những cơ chế phân phối hoặc vận chuyển chuyên biệt theo sản phẩm, nhưng phải được xác nhận rõ; không tự loại trừ hoặc tự coi đã có.

### 8.1. Không có cửa sổ hỏi request chưa chứng minh loại dữ liệu

Một màn hình không hỏi request có thể do chế độ ghi nhận, phân loại đối tượng, cách công cụ quản lý hoặc thiết lập môi trường. Không dùng hiện tượng đó làm bằng chứng chắc chắn rằng đây là dữ liệu chủ hoặc thay đổi không cần quản lý.

Ngược lại, có hỏi request chưa chứng minh mọi phần thay đổi đã được ghi đầy đủ. Cần đọc nội dung và các bước phụ thuộc.

### 8.2. Với môi trường cloud

Cloud có thể quản lý business configuration, client-independent fine-tuning, mở rộng và dữ liệu bằng các cơ chế riêng theo landscape. SAP có tài liệu phân loại transport cho Public Edition, nhưng phải chọn đúng bối cảnh hệ thống và công cụ đang được cung cấp. [Nguồn: SAP KBA 3482742 — Transport Management in S/4HANA Cloud](https://userapps.support.sap.com/sap/support/knowledge/en/3482742).

Không tự dùng SE09 hoặc một thao tác client copy truyền thống cho môi trường không cung cấp/không áp dụng cách đó. Cũng không mặc định mọi tenant cloud đều là một client tương đương để thao tác trực tiếp.

## 9. Tình huống: cấu hình đã có ở test nhưng vật tư chưa có

### 9.1. Landscape giả định

| Nơi | Vai trò |
|---|---|
| DEV/client 100 | Nơi duy trì cấu hình và dữ liệu mẫu ban đầu |
| DEV/client 200 | Client thử trong cùng hệ thống DEV |
| QAS/client 300 | Môi trường kiểm thử tiếp nhận cấu hình và dữ liệu theo kế hoạch riêng |

Các số client và tên hệ thống chỉ để minh họa. Không xem chúng là cấu trúc bắt buộc.

Dự án có:

1. Một quan hệ tổ chức P100 → C100 đã xác nhận là cấu hình phụ thuộc client trong môi trường.
2. Một định nghĩa CAL-A được xác nhận là xuyên client trong DEV và được các quy trình tại client 100/200 tham chiếu.
3. Material master VT01 và BP01, ban đầu mới được chuẩn bị ở DEV/client 100.
4. Kế hoạch đưa cấu hình liên quan sang QAS/client 300, còn dữ liệu chủ phải được chuẩn bị theo một bước riêng.

### 9.2. Hiện tượng

Sau triển khai cấu hình, người kiểm thử tại QAS/client 300 nhìn thấy P100/C100 nhưng không tạo được đơn mua VT01. Họ cho rằng transport thiếu và đề nghị import lại.

Chưa đủ bằng chứng để import lại. Cần kiểm tra:

- Request thực tế đã có đúng quan hệ và client đích chưa.
- VT01 có tồn tại và đủ dữ liệu tại P100 trong QAS/300 không.
- BP01 đã có phần mua/kế toán trong phạm vi yêu cầu chưa.
- Các điều kiện giá, kỳ, quyền và quy trình đã chuẩn bị chưa.

### 9.3. Bằng chứng và kết luận giả định

Giả sử đọc lại cho thấy quan hệ cấu hình đúng, nhưng VT01 và BP01 chưa được tạo/phân phối vào QAS/300 theo kế hoạch dữ liệu.

Kết luận là **thiếu bước chuẩn bị dữ liệu chủ**, không phải đã chứng minh import cấu hình thất bại. Người phụ trách dữ liệu cần dùng phương án được hỗ trợ để đưa đúng đối tượng/phạm vi sang, kiểm trùng và xác nhận kết quả.

Không tạo vật tư mới với mã tùy ý để né việc chuẩn bị đối tượng mục tiêu. Không sao chép toàn bộ client chỉ để bổ sung hai đối tượng khi chưa có phạm vi cùng thiết kế cho hoạt động đó.

## 10. Kiểm chứng bằng giao dịch có lượng và giá trị

Sau khi cấu hình cùng dữ liệu chủ tại QAS/300 được xác nhận đầy đủ, thực hiện ca mua nhập kho giả định:

| Dữ kiện | Giá trị |
|---|---|
| Company code / plant / storage location | C100 / P100 / S001 |
| Vật tư / nhà cung cấp | VT01 / BP01, đúng vai trò và dữ liệu tổ chức |
| Đơn vị / tiền tệ | Chiếc / VND |
| Lượng nhận và hóa đơn | 20 chiếc |
| Giá mua/định giá giả định | 100.000 VND/chiếc |
| Tồn đầu, công nợ đầu trong ca | 0 |

Giả định mua hàng có định giá, giá trị nhận bằng lượng nhân giá; không thuế, phí, ngoại tệ, chênh lệch giá, xuất dùng hoặc nghiệp vụ khác. Kỳ, quyền và tài khoản đúng. Chưa thanh toán.

```text
Giá trị nhận = 20 × 100.000 = 2.000.000 VND.
```

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận 20 chiếc tại P100/S001 | Hàng tồn 2.000.000 | GR/IR 2.000.000 |
| Hóa đơn BP01 tại C100 | GR/IR 2.000.000 | Phải trả 2.000.000 |

Kết quả cuối: tồn 20 chiếc trị giá 2.000.000 VND, GR/IR của chuỗi bằng không, phải trả BP01 Có 2.000.000 VND tại C100.

Bằng chứng này cho thấy cấu hình và dữ liệu chủ cùng đáp ứng ca tại QAS/300. Nó không chứng minh VT01 có ở DEV/200 hoặc một client khác. Muốn kết luận phạm vi khác, cần bằng chứng riêng.

Số hiệu tài khoản phải theo thiết kế; tên trong bảng chỉ mô tả chức năng. Một chứng từ tạo được nhưng thuộc sai client hoặc company code không đạt chỉ vì số tiền đúng.

## 11. Kiểm chứng tác động xuyên client mà không sửa ngẫu nhiên

Đối với CAL-A, không cần tự thay một ngày làm việc trên đối tượng dùng chung chỉ để xem ai bị ảnh hưởng. Có thể:

1. Xác nhận phân loại và định nghĩa dùng chung qua công cụ/tài liệu phù hợp.
2. Xác định những client/quy trình tham chiếu CAL-A trong phạm vi được giao.
3. Dùng dữ liệu xem hoặc ca lịch trên ngày đã được chọn để kiểm quy tắc hiện tại.
4. Nếu bài được giao thay đổi, dùng đối tượng/ca được chuẩn bị riêng, ghi trước/sau và kiểm tác động ở các nơi dùng đã xác định.
5. Đọc lại trạng thái tại hệ thống đích sau triển khai nếu có.

Không suy một chứng từ cũ sẽ tự tính lại ngày hoặc kế toán. Tạo/thay đổi theo đúng cơ chế kiểm thử đã chốt và ghi rõ sự kiện nào thực hiện xác định lại.

Nếu hai client cùng tham chiếu cùng định nghĩa xuyên client mà cho kết quả ngày khác, cần so dữ liệu khác như route, thời gian xử lý, ngày yêu cầu, trạng thái và logic ứng dụng. Định nghĩa dùng chung không đồng nghĩa mọi đầu vào quy trình đều giống nhau.

## 12. Cách đánh giá phạm vi ảnh hưởng trước thay đổi

| Câu hỏi | Cấu hình phụ thuộc client | Cấu hình xuyên client | Dữ liệu chủ |
|---|---|---|---|
| Nơi bắt đầu khoanh vùng | Client và các tổ chức dùng khóa đó | Toàn hệ thống cùng các nơi tham chiếu | Đối tượng, client và nhóm thuộc tính/tổ chức |
| Giao dịch đang mở | Có dùng quy tắc cũ/được xác định lại không? | Có giữ kết quả cũ hay đọc lại thiết lập chung? | Có dữ liệu đã sao chép hay cập nhật theo nguồn? |
| Bên cần phối hợp | Chủ quy trình của phạm vi | Những nhóm dùng chung cùng quản trị hệ thống | Chủ dữ liệu và bên dùng thuộc tính |
| Hồi quy cần thiết | Tổ hợp đổi và các nhánh liên quan | Nhiều nơi dùng trong cùng hệ thống khi có lý do | Quy trình mua/bán/kho/kế toán/sản xuất chịu tác động |
| Đích triển khai | Client đích cụ thể | Hệ thống đích cùng phạm vi sử dụng | Phạm vi phân phối và ánh xạ dữ liệu |

Đừng đánh giá chỉ bằng số bản ghi. Một thay đổi một dòng dùng chung có thể ảnh hưởng nhiều quy trình; nhiều bản ghi dữ liệu chủ có thể chỉ phục vụ một bộ dữ liệu thử nhỏ.

Cũng không coi client test trong cùng hệ thống là vùng cách ly hoàn toàn với thay đổi xuyên client. Nếu cần cách ly cho mục đích thử, người phụ trách kiến trúc phải xác nhận phương án; không tự giả định đổi số client là đủ.

## 13. Chẩn đoán những hiểu nhầm thường gặp

| Nhận định | Vì sao chưa đúng | Cách kiểm tra |
|---|---|---|
| “Material master là dùng chung nên xuyên client” | Dùng chung liên phân hệ khác với phạm vi client | Đọc mô hình dữ liệu và ngữ cảnh của vật tư |
| “Đã tạo C100 thì client nào cũng có” | Nhiều cấu hình tổ chức có bản riêng theo client | Xem đúng client đích |
| “Làm ở client test chỉ ảnh hưởng test” | Đối tượng có thể xuyên client | Xem client dependence của object/activity |
| “Xuyên client tức là tự sang production” | Phạm vi cùng hệ thống khác với triển khai giữa hệ thống | Xem route/gói và bằng chứng tại đích |
| “Có Workbench request nên mọi thứ là code” | Có thể chứa cấu hình xuyên client và các đối tượng khác | Đọc object list và loại dữ liệu |
| “Không hỏi request tức là dữ liệu chủ” | Có nhiều nguyên nhân từ chế độ/công cụ | Xem phân loại và cơ chế ghi nhận |
| “Import xanh thì dữ liệu chủ chắc đủ” | Request cấu hình không mặc định có application data | Kiểm dữ liệu chủ theo phương án riêng |
| “Cùng mã VT01 nên cùng dữ liệu” | Có thể khác client, plant hoặc thời điểm | Giữ đủ khóa và nguồn dữ liệu |
| “Calendar chung nên đơn cũ phải đổi ngày” | Chứng từ có thể giữ kết quả đã tính | Kiểm cơ chế xác định lại và trạng thái |

Không thay thiết lập quản trị client chỉ để vượt một lỗi lưu. Việc cho phép thay đổi và phạm vi của thay đổi là hai câu hỏi cần người có trách nhiệm xác nhận.

## 14. Phiếu phân loại một thay đổi

```text
Yêu cầu/hành vi cần thay đổi:
Hệ thống, client/ngữ cảnh, phiên bản:
Activity/đối tượng và khóa đầy đủ:
Loại: cấu hình / dữ liệu chủ / giao dịch / repository / phần khác.
Phạm vi client đã được xác nhận:
Phạm vi tổ chức và nơi sử dụng:
Nguồn bằng chứng phân loại:
Đối tượng phụ thuộc hoặc được sinh ra:
Cơ chế ghi nhận và triển khai:
Client/hệ thống/dữ liệu đích cần chuẩn bị:
Giao dịch và trạng thái bị ảnh hưởng:
Ca kiểm thử, lượng/giá trị kỳ vọng:
Phần còn chưa xác nhận và người xử lý:
```

Nếu chưa có bằng chứng, ghi “chưa xác nhận” thay vì chọn một loại để đi tiếp. Tên người thực hiện, nơi đăng nhập hoặc tiêu đề request không đủ làm căn cứ duy nhất.

Khi thay đổi đã được giao và điều kiện đủ, thực hiện theo quy trình môi trường; không biến mỗi lần đọc hay sửa nhỏ thành một quy trình phê duyệt mới ngoài yêu cầu. Điểm chính là biết và quản lý đúng phạm vi tác động.

## 15. Bài tập tự đối chiếu

Trong hệ thống DEV có client 110 và 210:

- OBJ-C được xác nhận là cấu hình phụ thuộc client; giá trị tại 110 là A, tại 210 là B.
- CAL-X được xác nhận là định nghĩa xuyên client, cả hai client có quy trình tham chiếu nó.
- VT10 mới có dữ liệu tại client 110, plant P110.
- Một request cấu hình đưa OBJ-C sang QAS/client 310; phương án chưa đưa VT10 sang.

Hãy trả lời trước khi xem phần đối chiếu:

1. Đổi OBJ-C tại DEV/110 có tự đổi bản riêng DEV/210 không?
2. Sửa CAL-X từ phiên DEV/110 có chỉ giới hạn 110 không?
3. Từ “xuyên client” có chứng minh CAL-X tại QAS đã đổi không?
4. Request OBJ-C đã import thành công có chứng minh VT10 sẵn sàng tại QAS/310 không?
5. VT10 mua được tại P110 có chứng minh đủ dữ liệu bán tại plant/kênh khác không?
6. Một chứng từ cũ không đổi ngày có phủ nhận CAL-X là xuyên client không?

### Tự đối chiếu

OBJ-C có bản phụ thuộc client nên đổi tại 110 không tự sửa bản riêng tại 210; nếu có thay đổi ở 210 cần kiểm tra hoạt động triển khai/copy khác.

CAL-X được xác nhận dùng chung trong DEV nên không giới hạn ở 110 chỉ vì phiên thay đổi đăng nhập tại đó. Những nơi sử dụng cùng định nghĩa trong DEV nằm trong phạm vi đánh giá. QAS là hệ thống khác và cần bằng chứng triển khai riêng.

Request cấu hình OBJ-C không tự chứng minh VT10 đã có dữ liệu tại QAS/310. Cần tạo/phân phối/migration theo phương án dữ liệu chủ và kiểm đúng phạm vi sử dụng.

Mua tại một plant không chứng minh đủ dữ liệu bán hoặc sản xuất tại phạm vi khác. Chứng từ cũ chưa đổi ngày cũng không phủ nhận phạm vi CAL-X, vì cần xác nhận khi nào ứng dụng đọc lại và tính lại lịch.

## 16. Tiêu chí nắm vững chủ đề

Bạn có thể phân biệt loại đối tượng với phạm vi client, giải thích nơi dữ liệu có bản riêng và nơi dùng chung, đồng thời chỉ ra cách triển khai đúng cho từng phần. Bạn cũng không dùng một dấu hiệu như cửa sổ request hoặc tên màn hình để kết luận toàn bộ phạm vi.

Khi kiểm thử, hãy nối cấu hình đã có hiệu lực với dữ liệu chủ đủ điều kiện và chứng từ thực tế tại đúng môi trường. Kết quả về tổ chức, trạng thái, số lượng, giá trị và bút toán là bằng chứng cuối cùng cho phạm vi nghiệp vụ đã được giao, bổ sung cho bằng chứng phân loại và triển khai đối tượng.