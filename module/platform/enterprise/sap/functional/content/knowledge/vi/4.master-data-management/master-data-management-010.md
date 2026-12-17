# Đối chiếu hiệu lực, phạm vi tổ chức và tính nhất quán của dữ liệu chủ

## 1. Dữ liệu tồn tại chưa có nghĩa dùng đúng trong giao dịch

Một vật tư có thể đã được tạo nhưng thiếu dữ liệu cho plant thực hiện. Một BP có thể có tên và thông tin kế toán nhưng chưa có phần mua hàng của purchasing organization cần dùng. Một cost center có thể hợp lệ từ tuần sau nhưng không dùng được cho ngày ghi nhận hiện tại. Một bản ghi giá có thể đúng số tiền nhưng đã hết hiệu lực.

**Đối chiếu dữ liệu chủ** là kiểm tra dữ liệu trong ngữ cảnh: đối tượng nào, phạm vi tổ chức nào, ngày nào và nghiệp vụ nào. Việc chỉ tìm thấy mã hoặc đếm đủ số bản ghi không đủ chứng minh dữ liệu sẵn sàng.

Trong **SAP_FUNCTIONAL**, kết quả phải được kiểm chứng qua tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics trong phạm vi liên quan. Một lỗi đơn vị tính có thể làm sai lượng nhận, giá trị tồn và chênh lệch kế toán; một phạm vi tổ chức thiếu có thể chặn bước mua hoặc bán dù dữ liệu chung vẫn đúng.

Sau bài này, người học có thể:

- Xây khóa đối chiếu đủ phạm vi và thời gian.
- Kiểm tra hiệu lực theo cơ chế của từng đối tượng.
- Phân biệt khác biệt hợp lệ với mâu thuẫn dữ liệu.
- Đối chiếu quan hệ giữa các dữ liệu chủ và chứng từ.
- Chọn cách sửa đúng lớp, rồi chứng minh lỗi đã được xử lý.

## 2. Khóa kiểm tra gồm nhiều hơn mã đối tượng

Một dòng kiểm tra nên được mô tả tối thiểu như sau:

```text
Đối tượng + phạm vi tổ chức + ngày/ngữ cảnh thời gian + nghiệp vụ cần thực hiện
```

Ví dụ:

```text
Supplier V-A + purchasing organization P100 + ngày của ca + tạo đơn mua
Cost center CC-A + controlling area A100/C100 + ngày ghi nhận + nhận chi phí
Material M + plant P100 + ngày sử dụng + nhận hàng có định giá
Material M + sales organization S100/kênh D1 + ngày giá + bán hàng
```

Đây là khóa kiểm tra nghiệp vụ, không phải tuyên bố mọi dữ liệu có cùng khóa kỹ thuật trong cơ sở dữ liệu. Phải dùng ứng dụng và tài liệu để xác định mức tổ chức của từng trường.

Nếu bỏ phạm vi hoặc ngày, người kiểm tra dễ so hai giá trị đúng trong hai ngữ cảnh khác nhau rồi kết luận sai, hoặc chấp nhận một bản ghi không thuộc giao dịch đang xử lý.

## 3. Đối chiếu phạm vi tổ chức của từng loại dữ liệu

### 3.1. Business Partner và customer/supplier

Cần phân biệt dữ liệu chung với phần theo company code, sales area hoặc purchasing organization. Dữ liệu chung đúng không tự tạo các phần mở rộng tổ chức.

| Nghiệp vụ | Phạm vi dữ liệu cần kiểm tra tiêu biểu |
|---|---|
| Ghi công nợ nhà cung cấp | Supplier FI theo company code và các điều kiện liên quan |
| Tạo đơn mua | Supplier purchasing theo purchasing organization của giao dịch |
| Bán hàng | Customer sales theo sales area hoặc quan hệ tham chiếu được thiết kế |
| Ghi công nợ khách hàng | Customer FI theo company code liên quan |

SAP mô tả dữ liệu supplier có phần dùng chung và phần riêng theo company code hoặc purchasing organization. [SAP Learning — Maintaining BP Master Data](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/maintaining-business-partner-master-data_b4f2836d-945e-4ee9-a1b4-312f32d42c6f).

Cần kiểm tra đúng vai trò và các trường quan trọng, không chỉ sự hiện diện của nhãn vai trò. Một phần tổ chức rỗng hoặc không phù hợp vẫn có thể khiến quy trình chưa sẵn sàng.

### 3.2. Vật tư hoặc sản phẩm

Dữ liệu vật tư tồn tại ở nhiều mức. Một số thuộc tính dùng chung; một số theo plant, storage location, sales organization/distribution channel hoặc mức định giá và phạm vi khác.

SAP mô tả dữ liệu bán hàng của vật tư có các mức tổ chức khác nhau, trong đó có client, plant và tổ hợp sales organization/distribution channel. [SAP Help — Material Master Organizational Structure](https://help.sap.com/docs/SAP_ERP/a428aae377ba4a1199c3ecc8b7f5f33d/048bc95360267214e10000000a174cb4.html?locale=en-US).

Không nên viết một quy tắc chung rằng “mọi trường bán hàng đều theo sales area”. Hãy xác định mức của đúng trường và đúng phần dữ liệu cần kiểm tra.

### 3.3. Dữ liệu quản trị chi phí

Đối với cost center, profit center, activity type và đối tượng chi phí, cần xác nhận controlling area, company code hoặc phạm vi gán phù hợp, cùng hiệu lực và trạng thái.

Một mã cost center ở controlling area khác không tự đáp ứng giao dịch hiện tại. Có activity type cũng chưa đủ nếu thiếu giá cho cặp cost center/activity type trong năm, kỳ và ngữ cảnh cần dùng.

### 3.4. Bản ghi điều kiện và dữ liệu quan hệ

Một số dữ liệu có khóa gồm nhiều đối tượng, ví dụ supplier/vật tư/tổ chức mua, khách/vật tư/tổ chức bán hoặc các khóa được cấu hình cho điều kiện. Cần đối chiếu đủ khóa và quan hệ tham chiếu nếu có.

Không tạo dữ liệu trùng cho mọi kênh nếu dự án đã thiết kế dùng tham chiếu chung; cũng không giả định dùng chung khi yêu cầu cần duy trì riêng. Phải kiểm tra cách hệ thống thực sự tìm dữ liệu.

## 4. Kiểm tra hiệu lực theo đúng cơ chế dữ liệu

### 4.1. Những kiểu thời gian khác nhau

| Cơ chế | Cách kiểm tra |
|---|---|
| Khoảng hiệu lực từ/đến | Ngày cần dùng có nằm trong khoảng theo quy tắc của đối tượng không? |
| Thuộc tính theo năm hoặc kỳ | Có dữ liệu đúng năm/kỳ và phiên bản không? |
| Bản ghi theo ngày xác định giá hoặc ngày quy đổi | Giao dịch đang dùng ngày nào để tìm? |
| Phiên bản hoặc trạng thái phát hành | Bản nào được phép dùng ở thời điểm nghiệp vụ? |
| Dữ liệu không có khoảng hiệu lực riêng | Kiểm tra trạng thái hiện tại, lịch sử và cách thay đổi được hỗ trợ |

Không thêm giả định mọi đối tượng đều có trường Valid From/Valid To. Cũng không lấy ngày hiện tại thay cho ngày nghiệp vụ một cách tự động.

### 4.2. Kiểm tra các ngày biên

Với đối tượng có khoảng hiệu lực, chọn ca trước ngày bắt đầu, đúng ngày bắt đầu, đúng ngày kết thúc và sau ngày kết thúc theo cách ứng dụng định nghĩa ranh giới. Với bản ghi mới thay bản ghi cũ, cần kiểm tra có khoảng trống hoặc chồng lấn không phù hợp không.

Với dữ liệu theo năm/kỳ, kiểm tra cả kỳ chuyển tiếp. Một giá hoạt động có ở tháng 12 chưa chứng minh tháng 1 năm sau đã có.

### 4.3. Quan hệ cũng phải nhất quán theo thời gian

Không chỉ kiểm tra từng đối tượng riêng. Quan hệ giữa chúng cần phù hợp trong khoảng sử dụng. Ví dụ, cost center và profit center được gán cần đáp ứng các điều kiện hiệu lực của ứng dụng.

Tài liệu SAP cho Manage Cost Centers mô tả điều kiện khoảng hiệu lực cost center nằm trong khoảng của profit center được gán trong phạm vi ứng dụng đó. [SAP Help — Editing Cost Center Validity Periods](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/83bce2cf705b4374aff174ca582efcea.html).

Khi báo cáo dùng ngày khóa để đọc thuộc tính, phải ghi ngày đó. Tên hiển thị tại ngày khóa hôm nay có thể khác tên hoặc thuộc tính tại ngày ghi nhận lịch sử, tùy cách báo cáo lấy dữ liệu.

### 4.4. Không phải mọi thuộc tính thay đổi độc lập theo thời gian

Một cost center có nhiều khoảng hiệu lực không có nghĩa mọi trường đều thay đổi riêng theo từng khoảng. SAP phân biệt trường phụ thuộc thời gian và không phụ thuộc thời gian; hành vi cụ thể cần kiểm tra theo hệ thống. [SAP KBA 2752349 — Time-Dependent Cost Center Fields](https://userapps.support.sap.com/sap/support/knowledge/en/2752349).

Do đó, trước khi sửa phải xác định trường nào đang được thay đổi và ảnh hưởng đến những khoảng nào. Không kéo hiệu lực hoặc ghi đè lịch sử chỉ để một ca thử đi qua.

## 5. Nhất quán không đồng nghĩa mọi giá trị phải giống nhau

### 5.1. Phân biệt ba tình huống

| Tình huống | Ví dụ | Kết luận |
|---|---|---|
| Giá trị phải thống nhất trong cùng ngữ nghĩa | Đơn vị tính cơ sở và tỷ lệ quy đổi chung đã được phê duyệt cho vật tư | Khác với quy tắc chuẩn là sai lệch cần xử lý |
| Giá trị được phép khác theo phạm vi | Giá chuẩn của vật tư ở hai plant là hai valuation area khác nhau | Không kết luận lỗi chỉ từ chênh lệch |
| Giá trị khác vì thời điểm hoặc phiên bản | Giá cũ và giá mới có hiệu lực ở hai khoảng khác nhau | Kiểm tra ngày giao dịch và bản được chọn |

Một mục tiêu “đồng bộ dữ liệu” không có nghĩa sao chép mọi trường từ plant A sang plant B. Plant B có thể có quy trình mua, kế hoạch hoặc định giá khác đã được phê duyệt.

### 5.2. Tạo quy tắc kiểm tra theo thuộc tính

Với mỗi trường trọng yếu, nên ghi:

- Nguồn có thẩm quyền.
- Mức tổ chức của trường.
- Giá trị hoặc miền giá trị được chấp nhận.
- Thời gian áp dụng.
- Quan hệ phụ thuộc.
- Quy tắc cho phép khác biệt.
- Người quyết định khi phát hiện mâu thuẫn.

Một quy tắc như “payment terms phải giống nhau ở mọi nơi” thường quá rộng. Dữ liệu theo sales area, purchasing organization và company code có thể có mục đích khác nhau. Cần xác định quy tắc nào doanh nghiệp thật sự yêu cầu và chứng từ lấy từ đâu.

### 5.3. Tính nhất quán ngữ nghĩa

Cùng một mã có thể có ý nghĩa khác giữa hệ thống nguồn và đích nếu chưa ánh xạ. Hai mã khác nhau có thể đại diện cùng thực thể theo bảng liên kết. Phải đối chiếu ý nghĩa trước khi so chuỗi ký tự.

Tương tự, số lượng “4” không có nghĩa nếu thiếu đơn vị. Bốn bao, bốn kilogram và bốn đơn vị giá có thể tạo kết quả khác nhau.

## 6. Kiểm tra đơn vị tính như một quan hệ dữ liệu chủ

### 6.1. Đơn vị cơ sở và đơn vị thay thế

Tồn vật tư được quản lý theo đơn vị cơ sở; các lượng nhập bằng đơn vị khác được quy đổi theo dữ liệu và cơ chế của hệ thống. Vì vậy, cần kiểm tra cả đơn vị lẫn hệ số. [SAP Help — Units of Measure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/a07cbd534f22b44ce10000000a174cb4.html).

Nếu doanh nghiệp quy định 1 BAG của vật tư M bằng 25 KG, việc chỉ có mã BAG trong danh mục chưa đủ. Phải có quan hệ đúng và dữ liệu giao dịch đang dùng đúng tỷ lệ đó.

### 6.2. Đơn vị đặt hàng khác đơn vị giá

Đơn mua có thể đặt theo một đơn vị nhưng giá tính theo đơn vị khác. Ngoài dữ liệu vật tư, thông tin từ purchasing info record hoặc chứng từ cũng có vai trò trong quy trình áp dụng.

SAP phân biệt order unit, order price unit và hệ số chuyển đổi trong đơn mua. Vì vậy, không chỉ kiểm tra material master rồi kết luận số lượng và giá trị của chứng từ hiện hữu chắc chắn đúng. [SAP Help — Units of Measure in Purchase Orders](https://help.sap.com/docs/SAP_ERP_SPV/967e1c2a6a8c4183b7e07d28e7574445/af7eb65334e6b54ce10000000a174cb4.html).

### 6.3. Sau thay đổi dữ liệu chủ, đọc lại chứng từ

Một chứng từ có thể đã nhận giá trị hoặc tỷ lệ từ thời điểm tạo, hoặc có quy tắc xác định lại riêng. Cần mở chứng từ, kiểm tra dữ liệu thật và nguồn của chúng.

Không mặc định sửa tỷ lệ trong master sẽ tự sửa mọi đơn đang mở, mọi chứng từ đã nhận hoặc mọi bút toán. Phải đánh giá phần giao dịch chịu ảnh hưởng và xử lý theo nghiệp vụ phù hợp.

## 7. Quy trình đối chiếu dữ liệu chủ

### Bước 1: Xác định giao dịch hoặc mục tiêu kiểm tra

Chọn một quy trình đủ cụ thể, ví dụ mua vật tư M tại P100 bằng supplier V-A, tổ chức mua P100, ghi nhận ở C100. Nếu đang điều tra lỗi, giữ chứng từ và thông báo nguyên vẹn.

### Bước 2: Lập danh sách dữ liệu cần có

Liệt kê các đối tượng, phạm vi, quan hệ, ngày và thuộc tính quyết định. Không kiểm tra mọi trường trong toàn hệ thống khi chỉ vài trường trọng yếu liên quan đến ca; cũng không bỏ qua phụ thuộc chỉ vì chúng thuộc nhóm khác.

### Bước 3: Thu thập ảnh chụp dữ liệu cùng ngữ cảnh

Đọc qua ứng dụng, báo cáo hoặc cách trích xuất được phép. Ghi thời điểm và bộ lọc. Nếu dữ liệu đang được thay đổi, cần mốc tham chiếu để không so một bản trước thay đổi với một bản sau thay đổi mà tưởng cùng trạng thái.

### Bước 4: Chạy các nhóm kiểm tra

Có thể tổ chức theo sáu nhóm:

1. **Tồn tại và duy nhất:** đúng đối tượng, không tạo bản sao ngoài phương án.
2. **Đầy đủ:** đủ dữ liệu ở các phạm vi cần dùng.
3. **Hợp lệ:** thuộc danh mục, định dạng và giới hạn được hỗ trợ.
4. **Hiệu lực:** đúng ngày, năm, kỳ, phiên bản và trạng thái.
5. **Quan hệ:** các đối tượng và gán liên quan phù hợp.
6. **Ngữ nghĩa:** giá trị thể hiện đúng ý định nghiệp vụ và đơn vị.

### Bước 5: Phân loại kết quả và người xử lý

Phân biệt lỗi đã xác nhận, khác biệt hợp lệ, thiếu bằng chứng và mục không áp dụng. Mỗi lỗi cần có đối tượng, khóa, giá trị thực tế, giá trị mong đợi, tác động, người phụ trách và cách kiểm tra lại.

### Bước 6: Sửa đúng lớp và kiểm chứng

Sửa ở nguồn có thẩm quyền hoặc nơi bảo trì được thiết kế. Nếu lỗi nằm ở dữ liệu giao dịch đã sao chép hoặc ánh xạ tích hợp, sửa master có thể mới giải quyết giao dịch về sau. Phải xác minh cả dữ liệu chủ lẫn chứng từ chịu ảnh hưởng.

## 8. Ma trận kiểm tra thực hành

| Mã quy tắc | Đối tượng và phạm vi | Điều kiện đạt | Bằng chứng |
|---|---|---|---|
| MD-01 | Supplier V-A/C100 | Có dữ liệu FI phù hợp với ghi công nợ của ca | Vai trò, company code, trường và trạng thái |
| MD-02 | Supplier V-A/purchasing organization P100 | Có phần mua phù hợp và không bị khóa cho ca | Phạm vi mua và dữ liệu trọng yếu |
| MD-03 | Material M/plant P100 | Đủ dữ liệu mua, nhận và định giá cần dùng | Các phần theo plant/valuation area |
| MD-04 | Material M/UoM | 1 BAG = 25 KG theo chuẩn đã duyệt của bài | Quan hệ chung và dữ liệu trên chứng từ |
| MD-05 | Material M/S100-D1 | Đủ phần bán theo thiết kế | Distribution chain và thuộc tính |
| MD-06 | Điều kiện giá của ca bán/ngày giá | Có bản ghi đúng khóa và còn hiệu lực | Bản ghi và kết quả tìm giá |
| MD-07 | CC-A/ngày ghi nhận | Đối tượng hợp lệ, đúng phạm vi và trạng thái | Khoảng hiệu lực, tổ chức, khóa |
| MD-08 | CC-A/profit center được gán | Quan hệ và hiệu lực phù hợp trong ứng dụng | Dữ liệu hai đối tượng và quan hệ |

Danh sách này dành cho tình huống có các nghiệp vụ tương ứng. Không biến mọi quy tắc thành điều kiện bắt buộc cho mọi vật tư hoặc BP. Một vật tư không bán trong phạm vi dự án không cần bị đánh lỗi vì chưa có dữ liệu của một kênh không sử dụng.

## 9. Tình huống tổng hợp: kiểm tra vào ngày 2027-01-05

### 9.1. Dữ kiện yêu cầu

Doanh nghiệp học tập muốn:

- Mua vật tư M tại plant P100, company code C100, purchasing organization P100, supplier V-A.
- Bán M qua sales organization S100 và kênh D1 khi dùng ca bán riêng.
- Ghi chi phí của một ca khác vào CC-A tại C100/A100 ngày 2027-01-05.

Dữ liệu đã được chủ nghiệp vụ xác nhận:

| Nội dung | Giá trị mong đợi |
|---|---|
| Đơn vị cơ sở M | KG |
| Quy đổi bao của M | 1 BAG = 25 KG |
| Giá chuẩn M tại P100 | 80.000 VND/KG |
| Giá chuẩn M tại P200 | 82.000 VND/KG, khác biệt đã được chấp nhận |
| Supplier | Cần FI C100 và purchasing organization P100 |
| Giá bán | Ca có ngày giá 2027-01-05 phải tìm được bản ghi hợp lệ theo khóa |
| CC-A | Cần được dùng cho ngày ghi nhận 2027-01-05, với gán profit center phù hợp |

P100 và P200 là hai phạm vi định giá riêng trong dữ kiện. Không có yêu cầu làm hai giá chuẩn bằng nhau. Các nhánh mua, bán và ghi chi phí là các ca kiểm tra độc lập, không cộng thành một giao dịch.

### 9.2. Dữ liệu quan sát

| Mục | Kết quả đọc được |
|---|---|
| V-A | Có phần FI C100; chưa có phần mua P100 |
| M | Có dữ liệu P100 và P200; đơn vị cơ sở KG; quy đổi đang là 1 BAG = 20 KG |
| M tại hai plant | Giá đúng 80.000 và 82.000 VND/KG theo dữ kiện |
| M/S100-D1 | Phần bán đã có |
| Bản ghi giá bán | Bản ghi duy nhất cho khóa cần dùng hết hiệu lực 2026-12-31; chưa có bản kế tiếp |
| CC-A | Khoảng hiệu lực bắt đầu 2027-01-10 |
| Profit center của CC-A | Đã có hiệu lực đủ trong khoảng cần xét; chưa phát hiện sai gán trong dữ kiện |

### 9.3. Kết luận từng mục

1. **Thiếu phạm vi supplier purchasing P100.** Phần FI C100 không thay cho phần mua. Cần mở rộng đúng đối tác, không tạo BP mới chỉ vì thiếu tổ chức mua.
2. **Sai quan hệ quy đổi BAG/KG.** Giá trị 20 khác chuẩn 25; cần xác minh nguồn, dữ liệu phụ thuộc và chứng từ đã dùng tỷ lệ này.
3. **Hai giá chuẩn khác nhau là khác biệt hợp lệ.** Không sửa P200 về 80.000 chỉ để hai màn hình giống nhau.
4. **Thiếu giá hợp lệ cho ngày giá 2027-01-05 theo khóa của ca.** Phần bán của vật tư đã có vẫn chưa đủ để xác định giá.
5. **CC-A chưa hợp lệ tại ngày yêu cầu.** Bắt đầu 2027-01-10 không đáp ứng ca ngày 2027-01-05. Cần xác nhận ngày nghiệp vụ và phương án dữ liệu, không tự kéo ngày bắt đầu về trước.
6. **Không có căn cứ sửa profit center trong tình huống.** Cần kiểm tra quan hệ theo quy tắc, nhưng dữ kiện hiện tại chưa chứng minh phần đó sai.

Nếu ca mua chưa tạo được đơn do supplier thiếu P100, đó là lỗi cần xử lý trước trong nhánh mua. Nó không làm lỗi quy đổi biến mất; cả hai cần có hồ sơ và ca xác minh riêng.

## 10. Nhánh kiểm chứng độc lập: lượng và bút toán khi quy đổi sai

### 10.1. Giả định cho phép tính

Để chỉ phân tích quan hệ đơn vị, giả định supplier, quyền và các điều kiện tạo đơn/nhận hàng trong nhánh này đã đủ. Đây là nhánh kiểm chứng riêng, không mô tả việc vượt lỗi thiếu P100 ở mục 9 mà không sửa.

Đơn mua đặt **4 BAG**, giá **2.000.000 VND cho 1 BAG**, tổng **8.000.000 VND**. Vật tư M ở P100 dùng giá chuẩn S **80.000 VND cho 1 KG**. Không thuế, phí, chênh lệch tỷ giá hoặc giao dịch khác. Nhận đủ 4 BAG theo tỷ lệ thực tế trên chứng từ; giá chuẩn không thay đổi. Chưa có hóa đơn.

Cần kiểm tra riêng tỷ lệ trên đơn mua và chứng từ nhận. Không mặc định nó luôn lấy giá trị hiện tại của material master nếu chứng từ đã được tạo trước đó.

### 10.2. Khi dữ liệu đúng: 1 BAG = 25 KG

```text
Lượng nhận cơ sở = 4 × 25 = 100 KG
Giá trị tồn tăng theo giá chuẩn = 100 × 80.000 = 8.000.000 VND
Giá trị nhận theo đơn mua = 4 × 2.000.000 = 8.000.000 VND
Chênh lệch giá trong giả định = 0 VND
```

Bút toán khái quát: Nợ tồn kho 8.000.000 VND, Có tài khoản trung gian nhận hàng/hóa đơn 8.000.000 VND.

### 10.3. Khi chứng từ dùng sai: 1 BAG = 20 KG

```text
Lượng cơ sở ghi nhận = 4 × 20 = 80 KG
Giá trị tồn theo giá chuẩn = 80 × 80.000 = 6.400.000 VND
Giá trị nhận theo đơn mua vẫn = 8.000.000 VND
Chênh lệch theo giả định = 1.600.000 VND
```

Với đúng các giả định về giá chuẩn và luồng nhận của nhánh này, bút toán khái quát là Nợ tồn kho 6.400.000, Nợ tài khoản chênh lệch giá 1.600.000, Có trung gian nhận hàng/hóa đơn 8.000.000 VND.

SAP mô tả định giá theo giá chuẩn và ghi chênh lệch vào tài khoản chênh lệch giá trong các giao dịch áp dụng. [SAP Help — Price Control](https://help.sap.com/docs/SAP_ERP/e4d7eb053c62465885b669e169116aa6/6a5eb6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.06.latest).

Bút toán này cân về số học nhưng kết quả nghiệp vụ vẫn sai: chứng từ chỉ ghi 80 KG trong khi chuẩn của bốn bao là 100 KG. Không kết luận dữ liệu đúng chỉ vì tổng Nợ bằng tổng Có hoặc tổng giá trị đơn mua không đổi.

Các kết quả trên phụ thuộc giả định giá chuẩn S và thông tin đơn giá/đơn vị. Nếu dùng moving average, đơn vị giá khác, phí hoặc quy trình khác, phải tính lại theo dữ kiện. Không áp con số 1.600.000 VND như một công thức chung cho mọi lỗi quy đổi.

### 10.4. Sau khi sửa dữ liệu chủ

Cần kiểm tra lại đơn mua, dữ liệu quy đổi trên chứng từ nhận và tác động đã phát sinh. Một chứng từ đã ghi sai không tự biến từ 80 thành 100 KG chỉ vì master hiện tại đã là 25.

Phương án xử lý giao dịch phải được xác nhận: có thể cần sửa chứng từ chưa ghi nhận, xác định lại dữ liệu theo khả năng, hoặc đảo và ghi nhận lại qua nghiệp vụ phù hợp. Giữ chứng từ gốc, chứng từ xử lý và kết quả ròng để đối chiếu.

## 11. Đối chiếu sau thay đổi hoặc sau migration

### 11.1. Ba tầng bằng chứng

| Tầng | Điều cần chứng minh |
|---|---|
| Dữ liệu đích | Đúng đối tượng, trường, phạm vi, hiệu lực và quan hệ |
| Quá trình | Nguồn, ánh xạ, thay đổi hoặc lần tải có kết quả rõ ràng |
| Nghiệp vụ | Ca đại diện sử dụng dữ liệu và tạo đầu ra đúng |

Số bản ghi khớp chỉ là một phần kiểm tra quá trình. Có thể tải đủ 1.000 vật tư nhưng sai tỷ lệ của một vật tư quan trọng; hoặc tạo đủ BP nhưng mở rộng vào sai tổ chức mua.

### 11.2. Kiểm tra sao chép có chọn phạm vi

Khi tạo tham chiếu từ dữ liệu mẫu, cần biết những phần nào được sao chép. SAP nêu trong chức năng Create with Reference của BP, nếu không chọn dữ liệu tổ chức cụ thể, có thể chỉ sao chép phần chung vào vai trò. [SAP Help — Create with Reference](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/74b0b157c81944ffaac6ebc07245b9dc/a8a7da1dc0d0476a9476d4c03d66a1e5.html).

Vì vậy, không đánh dấu đủ dữ liệu chỉ vì đã chọn “tạo theo mẫu”. Cần đọc lại từng mức cần cho quy trình.

### 11.3. Kiểm tra các đối tượng không thay đổi ngoài ý định

Nếu một trường là dùng chung, thay đổi có thể ảnh hưởng nhiều phạm vi. Chọn vài ca hồi quy có ý nghĩa: plant khác, kênh khác, chứng từ đang mở hoặc thời gian khác tùy vùng ảnh hưởng.

Không cần kiểm lại toàn bộ hệ thống sau mọi chỉnh sửa nhỏ. Mức kiểm tra phải theo các phụ thuộc và rủi ro thực tế của trường đã thay đổi.

## 12. Hồ sơ sai lệch và cách đóng vấn đề

```text
Mã sai lệch:
Quy trình và ca bị ảnh hưởng:
Môi trường, ngày kiểm tra và phiên bản dữ liệu:
Đối tượng, mã và phạm vi tổ chức:
Ngày hoặc khoảng thời gian cần sử dụng:
Trường hoặc quan hệ được kiểm tra:
Giá trị mong đợi và căn cứ:
Giá trị thực tế cùng bằng chứng:
Loại kết quả: lỗi / khác biệt hợp lệ / chưa đủ bằng chứng / không áp dụng
Ảnh hưởng tới giao dịch và chứng từ hiện hữu:
Nguồn có thẩm quyền và người phụ trách:
Cách sửa được chọn:
Kết quả đọc lại dữ liệu:
Ca kiểm chứng và đối chiếu sau sửa:
Việc còn mở và người xác nhận:
```

Đóng vấn đề khi dữ liệu đã sửa và tác động được kiểm chứng trong phạm vi. Nếu master đã đúng nhưng chứng từ cũ còn sai, phải ghi phần giao dịch còn mở; không đánh dấu toàn bộ hoàn tất chỉ bằng ảnh master mới.

## 13. Bài tập tự kiểm tra

### Đề bài

Dùng dữ kiện mục 9 và nhánh độc lập mục 10. Một học viên đề xuất:

1. V-A đã có FI C100 nên không cần phần mua P100.
2. Giá M ở P200 phải đổi từ 82.000 về 80.000 để dữ liệu nhất quán.
3. Bản ghi giá bán đã tồn tại nên bỏ qua ngày hết hiệu lực.
4. CC-A dùng được từ 2027-01-10 nên cứ đổi ngày ghi nhận ca từ 2027-01-05 sang ngày đó.
5. Chứng từ sai quy đổi vẫn cân Nợ/Có và tổng 8.000.000 nên nhận hàng đúng.
6. Sau khi sửa master thành 1 BAG = 25 KG, không cần kiểm tra chứng từ cũ.

Hãy sửa các đề xuất, nêu lượng và giá trị đúng của nhánh nhận hàng, rồi chọn những bằng chứng để đóng từng sai lệch.

### Gợi ý tự đối chiếu

**Supplier:** Dữ liệu FI theo company code khác dữ liệu mua theo purchasing organization. Cần mở rộng đúng đối tác vào P100 và kiểm tra các trường/trạng thái phù hợp, không tạo BP mới ngoài phương án.

**Giá plant:** Hai giá khác nhau đã được chấp nhận theo hai phạm vi định giá. Giữ sự khác biệt này; tính nhất quán nghĩa là phù hợp quy tắc theo phạm vi, không bắt mọi giá trị bằng nhau.

**Giá bán:** Ngày giá 2027-01-05 nằm sau hiệu lực của bản ghi duy nhất. Cần dữ liệu đúng khóa và ngày, rồi chứng minh chứng từ tìm được bản mong muốn.

**Cost center:** Ngày ghi nhận là dữ kiện nghiệp vụ, không tự đổi để vượt kiểm tra. Cần xác nhận CC-A, ngày và phương án dữ liệu với chủ nghiệp vụ/chủ dữ liệu; sau đó kiểm tra ca ở ngày đúng.

**Quy đổi:** Dữ liệu đúng cho bốn bao là 100 KG; giá trị tồn tăng 8.000.000 VND và chênh lệch bằng 0 trong giả định. Nếu dùng 20 KG/bao, chứng từ chỉ ghi 80 KG, tồn tăng 6.400.000 và có chênh lệch 1.600.000 VND theo nhánh giá chuẩn. Cân Nợ/Có không chứng minh số lượng đúng.

**Chứng từ cũ:** Cần đọc tỷ lệ trên đơn và chứng từ nhận, xác định tác động đã phát sinh và xử lý qua chức năng phù hợp. Giữ liên kết gốc/xử lý cùng lượng và giá trị ròng; master hiện tại không tự là bằng chứng lịch sử đã được sửa.

**Bằng chứng đóng:** Có dữ liệu tổ chức supplier, hiệu lực giá bán và kết quả tìm giá, dữ liệu CC-A theo ngày đã xác nhận, quy đổi master và chứng từ, chứng từ vật tư, bút toán liên quan, kết quả kiểm thử lại và phạm vi còn mở nếu có.

## 14. Tiêu chí chấp nhận

Dữ liệu chủ được xem là nhất quán khi đúng thực thể, đủ phạm vi cho quy trình, hợp lệ tại thời gian cần dùng và có các quan hệ phù hợp; những khác biệt được phép phải có căn cứ. Chứng từ thực tế cần sử dụng đúng dữ liệu đó và tạo lượng, giá trị, trạng thái mong đợi.

Kết luận nên nêu rõ đối tượng, phạm vi, ngày và ca đã kiểm. Một đối chiếu tốt giúp người khác biết dữ liệu nào đã sẵn sàng, dữ liệu nào còn thiếu và sai lệch nào nằm ở giao dịch hiện hữu thay vì master hiện tại.
