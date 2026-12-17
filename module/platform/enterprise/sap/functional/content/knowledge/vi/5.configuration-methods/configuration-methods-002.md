# Tra cứu cấu hình qua IMG hoặc công cụ cấu hình được cung cấp trong môi trường

Khi cần thay đổi hành vi SAP, câu hỏi đầu tiên không nên là “mã giao dịch nào để sửa?”. Functional cần xác định quy tắc đang chi phối hành vi, tìm hoạt động cấu hình đúng trong môi trường, đọc điều kiện của nó và đối chiếu với dữ liệu giao dịch thực tế.

IMG và các công cụ cấu hình giúp thực hiện công việc đó, nhưng chúng không thay cho việc hiểu nghiệp vụ. Một hoạt động có tên gần giống có thể điều khiển bước khác, áp dụng ở phạm vi khác hoặc chỉ là một phần của chuỗi xác định. Mở đúng màn hình cũng chưa chứng minh giá trị trên đó là nguyên nhân của sai lệch.

Bài học hướng dẫn phương pháp tra cứu trong bối cảnh SAP functional, từ mua hàng, bán hàng và logistics đến tài chính, kiểm soát chi phí và sản xuất. Trọng tâm là tìm và giải thích cấu hình; những ví dụ thay đổi là phương án cần đánh giá, không phải yêu cầu sửa một hệ thống cụ thể.

## 1. Phân biệt cấu hình, dữ liệu chủ và dữ liệu chứng từ

Trước tra cứu, xác định đang cần tìm loại dữ liệu nào.

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Cấu hình | Thiết lập danh mục, quan hệ hoặc quy tắc xử lý của hệ thống | Gán plant với company code, quy tắc xác định shipping point, tham số loại chứng từ |
| Dữ liệu chủ | Mô tả đối tượng và thuộc tính dùng lặp lại | Vật tư, đối tác, trung tâm chi phí, work center |
| Chứng từ/giao dịch | Ghi nhận yêu cầu hoặc sự kiện cụ thể | Đơn mua, nhận hàng, hóa đơn, xuất kho, xác nhận sản xuất |
| Quyền và cấu hình truy cập | Xác định người nào xem/làm gì trong phạm vi nào | Vai trò, nội dung ứng dụng và giới hạn tổ chức |
| Tích hợp/mở rộng | Đưa dữ liệu hoặc logic giữa các thành phần | Ánh xạ giao diện, quy tắc bổ sung, thông điệp |

Một số lĩnh vực có ranh giới thực hiện phức tạp; không phân loại chỉ từ tên trường. Điều quan trọng là nguồn quản lý, phạm vi ảnh hưởng và cách đưa thay đổi vào môi trường.

Ví dụ, đơn bán chọn sai shipping point có thể do plant trên dòng, loading group của vật tư, shipping conditions trên đơn hoặc quy tắc xác định. Không phải mọi trường hợp đều cần sửa cấu hình.

Giá mua hoặc giá bán sai cũng cần lần theo nguồn xác định giá. Không tự tìm một ô giá ở view kế toán rồi sửa để thay giá thương mại trên chứng từ.

## 2. Chọn công cụ theo sản phẩm và mô hình triển khai

| Bối cảnh | Công cụ có thể áp dụng | Điều cần xác nhận |
|---|---|---|
| Môi trường S/4HANA có SAP GUI/IMG phù hợp | SPRO, SAP Reference IMG hoặc Project IMG | Quyền, client, phạm vi hoạt động và quy trình thay đổi |
| Public Edition dùng SAP Central Business Configuration | Công cụ tổ chức/cấu hình và các activity được cung cấp | Workspace, project, hệ thống đích, phạm vi và phiên bản |
| Môi trường dùng Manage Your Solution | Configure Your Solution và hoạt động được cung cấp | Cách cấu hình thực tế của landscape, local version và quyền |
| Ứng dụng chuyên biệt hoặc giải pháp vệ tinh | Công cụ cấu hình riêng | Phạm vi sản phẩm và điểm nối với ERP |
| SAP Business One | Công cụ quản trị/thiết lập tương ứng sản phẩm | Không dùng đường dẫn IMG của S/4HANA làm hướng dẫn chung |

Không mặc định mọi hệ thống SAP đều có SPRO, hoặc mọi Public Edition đều có cùng cách điều hướng qua mọi thời kỳ. Dùng tài liệu đúng sản phẩm, edition, release và mô hình cấu hình của môi trường.

Nếu một tài liệu đưa nhiều lựa chọn như Configure Your Solution và SAP Central Business Configuration, chọn lựa chọn áp dụng; không thực hiện cả hai như hai bước bắt buộc liên tiếp.

## 3. Chuẩn hóa câu hỏi tra cứu

Một câu hỏi tốt gồm hiện tượng hoặc hành vi mục tiêu, đối tượng và phạm vi.

Câu chưa đủ:

> Tìm cấu hình giao hàng.

Câu đủ để bắt đầu:

> Với dòng đơn bán tại plant P100, shipping conditions 01 và loading group L002, vì sao hệ thống đề xuất SP01 trong khi yêu cầu đã thống nhất là SP02? Cần xác định nguồn đầu vào, hoạt động xác định shipping point và phạm vi bản ghi đang được sử dụng.

Mẫu ghi:

```text
Quy trình và sự kiện:
Hành vi hiện tại:
Hành vi mong muốn:
Sản phẩm/phiên bản/môi trường:
Loại chứng từ và đối tượng mẫu:
Tổ chức, ngày và trạng thái:
Dữ liệu đầu vào thực tế:
Thông báo hoặc kết quả:
Giả thuyết cần kiểm chứng:
```

Giữ giả thuyết khác với kết luận. “Có thể thiếu một dòng xác định” là hướng tra cứu; chỉ thành kết luận khi đã đối chiếu đúng đầu vào, quy tắc và kết quả.

## 4. Hiểu cấu trúc IMG trước khi dùng

SAP Reference IMG là cấu trúc các hoạt động Customizing do hệ thống cung cấp, tổ chức theo lĩnh vực và có tài liệu hoạt động. Project IMG hoặc project view có thể chỉ chọn một phần phục vụ dự án.

SAP mô tả IMG như danh sách phân cấp các hoạt động cùng documentation và các thông tin phân loại, chẳng hạn client dependence hoặc transport type trong bối cảnh hệ thống tương ứng. [Nguồn: SAP Learning — Customizing and Customizing Projects](https://learning.sap.com/courses/technical-implementation-and-operation-ii-of-sap-s-4hana-and-sap-business-suite/customizing-and-customizing-projects-1).

Phân biệt ba việc:

- **Mở nhánh cấu trúc:** giúp hiểu vị trí hoạt động trong lĩnh vực.
- **Mở documentation:** đọc mục đích, điều kiện và ảnh hưởng.
- **Thực hiện activity:** đi vào chức năng thiết lập, có thể cho phép thay đổi.

Không dùng biểu tượng chỉ theo trí nhớ từ một giao diện khác. Đọc tooltip hoặc nhãn để biết đang mở tài liệu hay thực hiện cấu hình.

### Project IMG không phải toàn bộ khả năng sản phẩm

Không thấy một activity trong Project IMG có thể do phạm vi/view dự án. Không được kết luận sản phẩm không hỗ trợ trước khi kiểm tra nguồn phù hợp và quyền truy cập.

Ngược lại, có activity trong SAP Reference IMG không chứng minh tính năng đã thuộc phạm vi triển khai, quyền sử dụng hoặc được cấu hình đủ. Nó là điểm bắt đầu để kiểm tra.

## 5. Tra cứu qua IMG theo một trình tự có thể lặp lại

### Bước 1 — Vào đúng môi trường và ngữ cảnh

Xác nhận hệ thống, client và quyền được giao. Nếu nhiệm vụ chỉ là tra cứu, ưu tiên chức năng xem và documentation; không lưu thay đổi ngoài mục tiêu.

### Bước 2 — Chọn SAP Reference IMG hoặc Project IMG phù hợp

Trong môi trường SAP GUI hỗ trợ, SPRO là điểm vào thường dùng. Mở IMG phù hợp phạm vi dự án, kiểm tra mình đang xem toàn bộ reference hay một project/view.

### Bước 3 — Tìm theo khái niệm và nhóm quy trình

Dùng từ khóa nghiệp vụ cùng thuật ngữ SAP tương ứng, ví dụ:

| Câu hỏi | Từ khóa khởi đầu |
|---|---|
| Plant thuộc công ty nào? | Assign Plant to Company Code |
| Vì sao chọn shipping point này? | Shipping Point Determination, Assign Shipping Points |
| Storage location thuộc đâu? | Maintain Storage Location |
| Quy tắc của loại đơn mua | Purchasing Document Type và các activity liên quan |
| Tính thời gian/chi phí công đoạn | Work Center Formulas, Scheduling, Costing |

Tìm kiếm là đầu mối. Sau khi thấy kết quả, đọc nhánh cha, mục đích và các activity cùng nhóm để tránh chọn một đối tượng có tên giống nhưng bối cảnh khác.

### Bước 4 — Mở tài liệu activity trước màn hình thiết lập

Đọc và ghi:

- Activity làm gì và không bao phủ những phần nào.
- Điều kiện trước, đối tượng tổ chức và danh mục cần có.
- Khóa lựa chọn, giá trị được phép và ý nghĩa từng cột.
- Hành vi xác định, thứ tự ưu tiên hoặc lựa chọn thay thế nếu có.
- Những hoạt động phụ thuộc và ví dụ kèm điều kiện.

Tài liệu IMG có thể ngắn. Khi còn thiếu, theo liên kết hoặc tra SAP Help đúng phiên bản, rồi đối chiếu với thiết kế dự án.

### Bước 5 — Đọc bản ghi đúng khóa và phạm vi

Mở cấu hình ở chế độ phù hợp, chọn đúng tổ chức và khóa. Ghi giá trị hiện tại cùng nguồn. Nếu màn hình mở ở chế độ sửa, chỉ xem theo quyền được giao và thoát mà không lưu khi không có thay đổi cần thực hiện.

Không xóa bộ lọc hoặc chọn mọi tổ chức để sửa hàng loạt chỉ vì chưa thấy bản ghi mục tiêu. Trước hết xác nhận khóa, phạm vi và quyền.

### Bước 6 — Ghi đường truy vết

Lưu tên activity, định danh nếu có, đường dẫn, môi trường, khóa bản ghi, giá trị, ngày kiểm tra và tài liệu đã dùng. Mã giao dịch có thể là đường tắt bổ sung, không thay cho ý nghĩa và phạm vi activity.

## 6. Tra cứu trong công cụ cấu hình cloud

### 6.1. SAP Central Business Configuration khi áp dụng

Xác nhận project/workspace và hệ thống đích trước. Vào danh sách hoạt động cấu hình được cung cấp, tìm theo tên hoặc ID activity mà tài liệu đúng môi trường chỉ ra.

Tài liệu SAP cho các kịch bản có hướng dẫn dùng Business Processes Configuration, tìm activity, chọn Open Documentation rồi đi theo liên kết sang môi trường S/4HANA để cấu hình. Đây là một mẫu đường đi cần chọn theo landscape thực tế, không phải cấu trúc giao diện bất biến. [Nguồn: SAP — ví dụ truy cập activity từ Central Business Configuration](https://help.sap.com/doc/c898e965ada1c359984c3d4ceb77d6a1/2608/en-US/BEG_S4CLD2608_BPD_EN_CN.pdf).

Kiểm tra thêm:

- Activity thuộc scope hoặc quốc gia nào.
- Đối tượng nằm trong thiết lập tổ chức hay cấu hình quy trình chi tiết.
- Trạng thái của phạm vi và việc triển khai vào đích.
- Thay đổi được quản lý/chuyển sang môi trường khác bằng cơ chế nào.
- Documentation đang mô tả giá trị mẫu hay yêu cầu bắt buộc.

Không xem chọn link từ project là bằng chứng bạn đang sửa đúng hệ thống. Khi sang ứng dụng đích, kiểm tra lại ngữ cảnh.

### 6.2. Configure Your Solution khi môi trường cung cấp

Trong bối cảnh áp dụng, SAP mô tả việc tìm configuration item bằng full-text search hoặc các trường chọn, sau đó xem các configuration activity được sắp theo trình tự. Quyền truy cập có liên quan đến các business catalog dành cho cấu hình. [Nguồn: SAP Help — Configuring Your Solution](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f86dc2eb1f8b48c880a7607213104b27/a61bfd9e1841446f8e608810c32af755.html).

Khi tra cứu:

1. Xác nhận local version/quốc gia nếu activity phụ thuộc.
2. Tìm item/activity bằng tên hoặc ID đúng tài liệu.
3. Mở documentation/configuration help.
4. Đọc điều kiện và chọn đúng khóa.
5. Ghi kết quả hiện tại cùng trạng thái môi trường.

Không thấy activity có thể do quyền, phạm vi hoặc mô hình cấu hình, không nhất thiết do tên tìm sai. Phải kiểm tra cả những nguyên nhân đó.

### 6.3. Không đoán ID activity

Cùng tên nghiệp vụ có thể xuất hiện trong nhiều activity. ID hữu ích để định danh nhưng cần lấy từ nguồn đúng phiên bản hoặc màn hình thực tế. Không bịa một số SSCUI/ID từ trí nhớ để đưa vào hướng dẫn.

Một ID tìm được trên tài liệu cũ cần được xác nhận còn áp dụng và có cùng ý nghĩa ở môi trường hiện tại.

## 7. Đọc thông tin kỹ thuật đủ để hiểu phạm vi ảnh hưởng

Một số activity có thể tác động nhiều client hoặc dùng cơ chế transport khác nhau. Trong môi trường IMG tương ứng, SAP có thông tin client dependence và transport type để hỗ trợ phân tích. Không suy mọi cấu hình đều chỉ ảnh hưởng client đang đăng nhập hoặc đều tự được ghi vào cùng loại request. [Nguồn: SAP Learning — Customizing Procedure và transport type](https://learning.sap.com/courses/technical-implementation-and-operation-ii-of-sap-s-4hana-and-sap-business-suite/customizing-procedure-1).

Thông tin cần ghi khi dự kiến thay đổi:

| Nội dung | Ý nghĩa thực hành |
|---|---|
| Phụ thuộc client | Phạm vi dữ liệu có thể bị ảnh hưởng |
| Phụ thuộc ngôn ngữ/quốc gia | Mô tả hoặc giá trị nào chỉ có hiệu lực ở phạm vi cụ thể |
| Loại đối tượng và cách ghi nhận thay đổi | Cơ chế quản lý/chuyển đổi môi trường phù hợp |
| Điều kiện triển khai | Thứ tự phụ thuộc và các bước không tự chuyển |
| Lịch sử thay đổi nếu có | Ai thay gì và khi nào, trong giới hạn log được cung cấp |

Không coi một màn hình dữ liệu là lý do để cập nhật trực tiếp bảng kỹ thuật. Dùng activity hoặc giao diện được hỗ trợ; kỹ thuật lưu chỉ giúp giải thích, không tự mở rộng phương thức thay đổi.

Bài tra cứu không cần tạo transport request nếu không có thay đổi được thực hiện. Nếu một cửa sổ yêu cầu lưu xuất hiện bất ngờ, kiểm tra mình đã sửa dữ liệu gì và xử lý theo quyền/phạm vi, không lưu để đóng nhanh.

## 8. Tình huống tra cứu: shipping point được đề xuất không đúng

### 8.1. Dữ kiện nghiệp vụ

Môi trường đào tạo S/4HANA có dữ liệu:

| Nội dung | Giá trị giả định |
|---|---|
| Plant | P100 |
| Shipping conditions thực tế trên SO01 | 01 |
| Vật tư / loading group | VT01 / L002 |
| Shipping point thực tế trên dòng | SP01 |
| Hành vi mong muốn đã thống nhất | Tổ hợp này dùng SP02 để xử lý hàng cần cẩu |
| Trạng thái SO01 | Chưa có outbound delivery |

Giả định dữ liệu được xem là của cùng môi trường, cùng dòng và cùng thời điểm; mục tiêu hiện tại là tìm nguyên nhân, chưa giao thay đổi cấu hình.

### 8.2. Xây dựng các giả thuyết

| Giả thuyết | Bằng chứng cần kiểm |
|---|---|
| Plant thực tế khác P100 khi xác định | Dòng đơn và nguồn plant |
| Shipping conditions đã bị ghi đè | Giá trị thực tế và quy tắc nguồn của loại đơn |
| Loading group khác L002 tại phạm vi liên quan | Dữ liệu vật tư và thời điểm có hiệu lực |
| Bản ghi xác định đang trỏ SP01 | Khóa 01/L002/P100 trong activity phù hợp |
| SP02 chưa được phép cho P100 | Quan hệ tổ chức và điều kiện lựa chọn |
| Người dùng đã chọn một giá trị thay thế | Dữ liệu chứng từ/lịch sử có thể xem |
| Mở rộng logic thay đổi đề xuất | Thiết kế và bằng chứng xử lý liên quan |

Không kiểm mọi giả thuyết bằng cách sửa dữ liệu rồi tạo lại đơn nhiều lần. Bắt đầu bằng đọc chứng từ, nguồn và cấu hình.

### 8.3. Tìm hoạt động phù hợp

Trong IMG phù hợp, nhóm thường liên quan:

```text
Logistics Execution
→ Shipping
→ Basic Shipping Functions
→ Shipping Point and Goods Receiving Point Determination
→ Assign Shipping Points
```

Trong công cụ cấu hình khác, tìm activity tương ứng được tài liệu môi trường cung cấp.

SAP mô tả shipping point có thể được xác định theo plant hoặc tổ hợp thêm shipping condition/loading group tùy cấu hình, cùng các giá trị đề xuất/thay thế. Vì vậy phải xác nhận quy tắc đang dùng chứ không chỉ thuộc lòng ba trường. [Nguồn: SAP Help — Shipping Points](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/5d1bbf53d25ab64ce10000000a174cb4.html?locale=en-US).

### 8.4. Ghi kết quả tra cứu giả định

Sau đọc lại, giả sử thu được:

- SO01 thực tế có P100, shipping conditions 01, loading group liên quan là L002.
- Quan hệ P100/SP02 đã tồn tại.
- Activity xác định hiện có dòng 01/L002/P100 → SP01.
- Không có bằng chứng lựa chọn tay hoặc logic bổ sung thay đổi kết quả.

Kết luận phù hợp:

> Dữ liệu đầu vào của SO01 khớp tổ hợp mục tiêu; bản ghi xác định hiện tại đề xuất SP01, phù hợp hành vi quan sát. Yêu cầu đã thống nhất là SP02 nên có khoảng cách giữa cấu hình hiện tại và hành vi mục tiêu. Cần đánh giá phạm vi sử dụng tổ hợp này, ảnh hưởng đến đơn đang mở, lịch và giao hàng trước khi triển khai thay đổi.

Đây là kết quả tra cứu có thể chuyển sang thiết kế sửa, không phải bằng chứng đã sửa xong.

### 8.5. Ca kiểm chứng dự kiến cho phương án sửa

Nếu bước thay đổi sau đó được giao và thực hiện:

- Tạo đơn mới có cùng tổ hợp, kiểm tra đề xuất SP02.
- Kiểm tra tổ hợp L001 khác vẫn giữ kết quả theo yêu cầu.
- Thử delivery và trạng thái chọn dòng theo quy trình đã xác nhận.
- Kiểm tra lịch xử lý nếu SP02 có lịch/giờ hoặc tham số khác.
- Đánh giá SO01 đang mở giữ hay xác định lại dữ liệu theo thiết kế; không mặc định tự đổi.

Không đổi loading group VT01 chỉ để hệ thống chọn SP02 nếu loading group L002 đang mô tả đúng yêu cầu thiết bị. Cách sửa phải giữ ý nghĩa dữ liệu.

## 9. Một activity thường chỉ là một mắt xích

Ví dụ, muốn nhận hàng có định giá thành công có thể cần:

```text
Quan hệ tổ chức
+ dữ liệu vật tư/đối tác
+ loại nghiệp vụ và điều kiện chứng từ
+ dữ liệu định giá và xác định tài khoản
+ kỳ, quyền và các điều kiện xử lý
→ nhận hàng cùng bút toán phù hợp.
```

Không kỳ vọng một activity “xác định tài khoản” giải quyết mọi nguyên nhân của lỗi ghi sổ. Phải xem thông báo, đầu vào và phụ thuộc.

Tương tự:

| Hiện tượng | Các nhóm có thể liên quan |
|---|---|
| Sai tài khoản tồn | Valuation class/area, loại nghiệp vụ, quy tắc tài khoản và dữ liệu chứng từ |
| Không mua được cho plant | Assignment mua, dữ liệu vật tư/nhà cung cấp, loại chứng từ và quyền |
| Không tạo được lệnh | Dữ liệu sản xuất, lựa chọn version, trạng thái, hiệu lực và cấu hình loại lệnh |
| Chi phí công đoạn bằng không | Work center, công thức, activity type, rate, ngày và cách costing |
| Không thấy trường trên giao diện | Loại đối tượng, trạng thái, field control, quyền, phiên bản hoặc mở rộng |

Tra cứu tốt giúp thu hẹp nhóm nguyên nhân bằng bằng chứng. Nó không bắt đầu bằng việc sửa tất cả những nơi có từ khóa gần giống.

## 10. Liên kết cấu hình với kỳ vọng kế toán và chi phí

Giả sử bạn đang tìm cấu hình cho vật tư mua nhập kho tại C100/P100. Ca dự kiến nhận 20 chiếc, đơn giá/định giá giả định 100.000 VND/chiếc, không thuế/phí/chênh lệch, chưa hóa đơn.

Trong bộ giả định giản lược:

```text
Giá trị nhận = 20 × 100.000 = 2.000.000 VND.
Nợ hàng tồn kho 2.000.000.
Có GR/IR 2.000.000.
```

Để kiểm tra tài khoản thực tế, cần giữ plant, phạm vi định giá, valuation class và loại nghiệp vụ thực sự được dùng, cùng cấu hình liên quan. Tên tài khoản ở đây chỉ theo chức năng, không ấn định số hiệu.

Nếu chứng từ dùng vật tư khác hoặc nhận vào plant khác, việc đọc đúng một dòng cấu hình của P100 không giải thích được bút toán. Phải nối từ chứng từ về khóa thực tế rồi mới so cấu hình.

Với kiểm soát chi phí, còn cần đối tượng và kỳ phù hợp. Ví dụ, thời gian 2 giờ nhân rate 150.000 VND/giờ cho chi phí dự kiến 300.000 VND chỉ có ý nghĩa nếu công thức, đơn vị, activity type và nguồn giá đều khớp. Không tìm một “tham số chi phí” chung để thay cho chuỗi căn cứ này.

## 11. Ghi chép kết quả tra cứu để người khác dùng lại

Một phiếu ngắn:

```text
Câu hỏi nghiệp vụ/hiện tượng:
Môi trường và phiên bản:
Công cụ cấu hình đang dùng:
Activity: tên + ID nếu được xác nhận.
Đường dẫn hoặc cách tìm:
Documentation và điều kiện áp dụng:
Khóa tổ chức/quy tắc:
Giá trị hiện tại:
Dữ liệu chứng từ đối chiếu:
Phụ thuộc và phạm vi ảnh hưởng:
Kết luận, mức chắc chắn và điểm chưa xác nhận:
Ca kiểm chứng đề xuất:
```

Một ảnh màn hình có thể là bằng chứng bổ sung, nhưng không thay mô tả khóa và ý nghĩa. Tên activity có thể đổi theo ngôn ngữ hoặc giao diện; giữ ID được xác nhận và bối cảnh giúp tái tra cứu.

Khi không tìm thấy activity, ghi đã tìm trong công cụ/project nào, từ khóa nào và điều kiện môi trường. Kết luận “chưa tìm thấy trong phạm vi đang xem” chính xác hơn “SAP không có cấu hình này”.

Nếu có liên kết đến tài liệu hoặc màn hình, kiểm tra người tiếp nhận có cùng môi trường/quyền; không coi liên kết đó là hướng dẫn phổ quát cho mọi hệ thống.

## 12. Những lỗi tra cứu thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhớ mã giao dịch nhưng không hiểu mục đích | Mở đúng chương trình cho sai nhu cầu | Đọc activity và documentation |
| Dùng tài liệu của edition/release khác | Tìm trường hoặc khả năng không áp dụng | Xác nhận môi trường trước |
| Chỉ xem Project IMG rồi kết luận không có | Bỏ sót phần nằm ngoài project view | Xác nhận phạm vi và nguồn tra phù hợp |
| Dùng giá trị mẫu như quy tắc bắt buộc | Cấu hình không đúng doanh nghiệp | Tách ví dụ với quyết định thiết kế |
| Bỏ khóa tổ chức | Đọc hoặc sửa nhầm phạm vi | Ghi đầy đủ tổ hợp khóa |
| Nhầm định nghĩa với assignment/xác định | Tạo được mã nhưng giao dịch không sử dụng | Kiểm tra các mắt xích riêng |
| Thay cấu hình để bù dữ liệu chủ sai | Lan ảnh hưởng sang giao dịch đúng khác | Xác định nguồn sai lệch trước |
| Coi lưu cấu hình là nghiệm thu | Chưa chứng minh hành vi liên phân hệ | Kiểm thử chứng từ, lượng và giá trị |
| Dùng chỉnh bảng trực tiếp thay activity | Bỏ kiểm tra và cơ chế quản lý được hỗ trợ | Dùng công cụ và quyền phù hợp |
| Tìm trên development nhưng kết luận test | Thiếu trạng thái triển khai thực tế | Đọc lại đúng môi trường cần kiểm |

## 13. Bài tập tự thực hành

Người dùng nói không nhận được hàng vào storage location S002 của plant P200. Họ đưa ảnh một activity có S002 nhưng ảnh không ghi rõ plant. Bạn đang được giao tra cứu, chưa có yêu cầu sửa.

Dữ kiện ban đầu:

- Chứng từ nguồn hiện dùng plant P200.
- Ảnh cấu hình S002 được chụp từ một client khác.
- Chưa xác nhận S002 có trong P200 của môi trường thực hành.
- Chưa xác nhận dữ liệu VT01 ở P200/S002 và quyền tác vụ.
- Chưa có nguyên văn thông báo lỗi.

Hãy trả lời trước khi xem đối chiếu:

1. Ảnh có S002 đã chứng minh cấu hình đủ chưa?
2. Cần thu dữ kiện nào trước khi đề xuất tạo thêm S002?
3. Dùng từ khóa/activity nào làm điểm tra cứu?
4. Có nên lưu một bản ghi mới chỉ để thử không?
5. Viết kết luận tạm thời có giới hạn rõ.

### Tự đối chiếu

Ảnh chưa chứng minh đúng tổ hợp P200/S002 trong đúng môi trường/client. Cần định danh nơi thực hành, thông báo, dòng chứng từ, tổ hợp tổ chức, dữ liệu vật tư và phạm vi quyền.

Điểm tra cứu cấu trúc là activity Maintain Storage Location hoặc hoạt động tương ứng của công cụ môi trường, đọc documentation rồi chọn đúng plant. Sau đó phân biệt mã tổ chức tồn tại với việc VT01 đủ dữ liệu và giao dịch đủ điều kiện.

Chưa cần tạo bản ghi để dò. Nếu tổ hợp đã có, nguyên nhân có thể nằm ở dữ liệu hoặc bước xử lý khác. Nếu chưa có và yêu cầu đúng là cần nó, đó là kết quả để đánh giá thay đổi có phạm vi cùng ca kiểm thử.

Kết luận tạm thời phù hợp:

> Chưa xác nhận P200/S002 tồn tại trong ngữ cảnh thực hành; ảnh từ client khác không đủ bằng chứng. Cần đọc activity đúng môi trường và thu thông báo cùng dữ liệu VT01, quyền tác vụ. Chưa có căn cứ sửa cấu hình trước khi các điểm này được xác nhận.

## 14. Tiêu chí tra cứu hoàn tất

Bạn có thể chỉ ra hoạt động cấu hình đúng hoặc giải thích vì sao chưa xác định được; mô tả khóa và giá trị hiện tại; nối chúng với dữ liệu trên chứng từ; đồng thời nêu phụ thuộc và giới hạn áp dụng.

Kết quả tra cứu tốt là cơ sở để quyết định có cần thay đổi hay không và kiểm chứng thay đổi bằng gì. Khi nối được activity với quy tắc, dữ liệu và tác động lượng/giá trị, functional có thể cấu hình có căn cứ thay vì chỉ làm theo một đường dẫn hoặc mã giao dịch được truyền lại.