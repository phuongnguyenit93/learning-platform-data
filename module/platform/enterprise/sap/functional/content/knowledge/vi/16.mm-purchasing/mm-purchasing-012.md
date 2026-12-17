# Kiểm chứng thời điểm phát sinh nghĩa vụ thanh toán khi rút dùng hàng ký gửi

Một xe hàng đã vào kho chưa đủ để kết luận doanh nghiệp đã phải trả tiền cho nhà cung cấp. Với **supplier consignment**, vật tư có thể nằm tại cơ sở của doanh nghiệp nhưng vẫn là hàng của nhà cung cấp. Mốc cần kiểm là giao dịch rút khỏi tồn ký gửi để sử dụng hoặc chuyển vào tồn thuộc doanh nghiệp, sau đó mới đến quyết toán ký gửi và thanh toán.

Bài thuộc phạm vi SAP Functional: nối cấu hình mua hàng, tồn kho và logistics với tài chính, kiểm soát chi phí và việc cấp vật tư cho sản xuất. Người học cần đối chiếu dữ liệu chủ, chứng từ vật tư và bút toán; không chỉ đọc một trạng thái PO hoặc số dư nhà cung cấp.

Case K12 trong bài là dữ liệu giả lập tự chứa. Các mã tổ chức, account, giá, ngày và quy tắc thực hành phải được map vào môi trường thử phù hợp. Bài trình bày cách thiết kế kiểm chứng, không xác nhận đã chạy trên một tenant cụ thể.

## 1. Kết luận cần chứng minh

### 1.1. Bốn mốc khác nhau

Trong luồng supplier consignment chuẩn đang xét:

| Mốc | Ý nghĩa cần kiểm | Không được suy diễn |
|---|---|---|
| Nhận vào tồn ký gửi K | Tăng lượng ký gửi theo nhà cung cấp; nhận hàng không định giá trong luồng này | Không mặc định tạo tồn có giá trị thuộc doanh nghiệp hoặc khoản phải trả AP |
| Rút dùng từ K hoặc chuyển K sang own stock | Tạo giá trị nghĩa vụ ký gửi đối với nhà cung cấp | Không chờ đến khi chạy settlement mới ghi nhận rằng đã rút hàng |
| Settlement ký gửi | Kết chuyển nghĩa vụ ký gửi sang tài khoản nhà cung cấp theo chứng từ quyết toán | Không đồng nghĩa đã chuyển tiền |
| Thanh toán | Xử lý khoản phải trả bằng quy trình FI/payment được phép | Không dùng ngày payment làm ngày phát sinh withdrawal |

SAP mô tả việc rút hàng ký gửi hoặc chuyển sang tồn thuộc doanh nghiệp là sự kiện tạo nghĩa vụ với nhà cung cấp; các nghĩa vụ này được quyết toán định kỳ. Trong mô hình đó, người mua quyết toán dựa trên các lần rút dùng thay vì chờ hóa đơn nhà cung cấp gửi. [Settling Consignment Liabilities — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/c661bd534f22b44ce10000000a174cb4.html?version=6.18.latest).

Trong bài, “nghĩa vụ ký gửi” chỉ phần liability được ghi nhận ở bước withdrawal/transfer. “Khoản phải trả nhà cung cấp” chỉ phần đã được đưa vào supplier account qua settlement. Cách gọi này giúp tránh câu mơ hồ “chưa settlement nên chưa nợ”.

### 1.2. Câu hỏi nghiệm thu

Một kết quả kiểm chứng tốt phải trả lời đủ:

1. Đã nhận, rút, chuyển hoặc đảo bao nhiêu vật tư, của nhà cung cấp nào?
2. Giao dịch nào làm thay đổi quyền sở hữu/tồn ký gửi trong quy trình đang triển khai?
3. Chứng từ kế toán nào xuất hiện cùng giao dịch đó, ghi nhận bao nhiêu và vào kỳ nào?
4. Giá được dùng từ nguồn nào, có hiệu lực tại mốc liên quan không?
5. Giao dịch đã được settlement chưa; nếu rồi, settlement nào chứa nó?
6. Nghĩa vụ đang nằm ở tài khoản ký gửi hay supplier open item?
7. Đã trả tiền hay mới được quyết toán; chứng từ nào chứng minh?

Không dùng một câu trả lời cho cả bảy câu hỏi. Chẳng hạn, supplier line item chưa có không phủ định liability ở tài khoản ký gửi; tồn K còn 50 EA không cho biết 50 EA đã rút được định giá bao nhiêu.

### 1.3. Phạm vi của nhận định

Bài xét **hàng ký gửi từ nhà cung cấp trong MM**, không phải customer consignment trong SD, hàng gửi gia công, hàng khách hàng gửi giữ, pipeline hoặc mọi hợp đồng thương mại có chữ “ký gửi”.

Nhận định về bút toán là hành vi quy trình SAP trong fixture đã nêu. Điều khoản hợp đồng, yêu cầu địa phương, thuế và thiết kế riêng có thể đòi hỏi quy trình khác; phải đối chiếu thiết kế được phê duyệt trước khi áp expected vào tenant. Không biến mô tả hệ thống thành kết luận pháp lý cho mọi hợp đồng.

## 2. Mô hình trạng thái để đọc chứng từ

### 2.1. Ba câu hỏi về cùng một kiện hàng

| Góc nhìn | Câu hỏi | Ví dụ |
|---|---|---|
| Vị trí vật lý | Hàng đang ở đâu? | Kho của doanh nghiệp, khu vực K01 |
| Chủ thể sở hữu trong luồng ký gửi | Hàng còn thuộc nhà cung cấp không? | Special stock K của SUP-A12 |
| Giá trị và nghĩa vụ trong sổ doanh nghiệp | Đã ghi tồn/chi phí và liability chưa? | Chưa ở GR K; có khi withdrawal |

Chuyển vị trí vật lý không luôn đồng nghĩa chuyển quyền sở hữu. Ngược lại, chuyển từ K sang own stock có thể tạo nghĩa vụ dù kiện hàng vẫn nằm cùng vị trí kho và chưa được sản xuất tiêu thụ.

Vì vậy, biên bản “đã đưa vào kho” và “đã đưa ra dây chuyền” phải được nối tới đúng movement và special stock. Tên kho trên bảng tính không thay được bản chất giao dịch.

### 2.2. Sơ đồ luồng kiểm

~~~mermaid
flowchart LR
    A["Nhận hàng vào special stock K"] --> B["Tồn K theo supplier"]
    B --> C["Rút trực tiếp cho cost center / order"]
    B --> D["Chuyển K sang own stock"]
    C --> E["Liability ký gửi"]
    D --> E
    D --> F["Xuất dùng own stock sau đó"]
    E --> G["Settlement"]
    G --> H["Supplier open item"]
    H --> I["Payment / clearing"]
~~~

Nhánh F không quay lại tạo liability ký gửi lần thứ hai cho cùng lượng đã chuyển sang own stock. Khi cấp tiếp own stock cho cost center, đó là bước tiêu dùng tài sản đã thuộc doanh nghiệp.

### 2.3. Tồn lượng không phải tồn có giá trị

Consignment stock được theo dõi riêng theo supplier; vật tư vẫn dùng cùng mã material với own stock. Có thể có tồn own và K trong cùng storage location. Trong luồng chuẩn, tồn K không được định giá như tồn sở hữu của doanh nghiệp. [Outlining Supplier Consignment — SAP Learning](https://learning.sap.com/courses/detailing-subcontracting-and-supplier-consignment/outlining-supplier-consignment_be5a11cc-76d2-4d91-be31-685dea6faa6a).

Một báo cáo “tổng tồn vật lý 100 EA” có thể gồm:

~~~text
Supplier consignment K: 80 EA.
Own unrestricted stock: 20 EA.
Tổng lượng tại cơ sở: 100 EA.
Giá trị inventory của doanh nghiệp không được tính bằng 100 EA × giá own stock.
~~~

Nếu kiểm kê thấy đủ 100 EA nhưng tất cả đều đang ghi là own stock, lượng vật lý đúng vẫn chưa chứng minh phân loại sở hữu và liability đúng.

### 2.4. Chỉ báo K có hai ngữ cảnh

- **Item category Consignment trên PO** định hướng quá trình mua hàng ký gửi.
- **Special stock indicator K trên giao dịch tồn kho** xác định nguồn/đích tồn ký gửi theo supplier.

Không đánh đồng hai field chỉ vì cùng chữ K. PO đúng category nhưng giao dịch xuất dùng lại rút từ own stock có thể không thực hiện ý định rút ký gửi. Ngược lại, cần đọc chứng từ vật tư thực tế để biết supplier nào đã bị giảm tồn.

## 3. Dữ liệu chủ và cấu hình cần xác minh

### 3.1. Checklist trước khi tạo giao dịch

| Nhóm | Cần có | Rủi ro nếu thiếu hoặc sai |
|---|---|---|
| Material | Plant, UoM, valuation/price control và dữ liệu liên quan | Sai đơn vị, sai nơi ghi giá trị |
| Supplier | Đúng business partner/supplier và company/purchasing data | Liability hoặc settlement sang sai đối tượng |
| Consignment purchasing info record | Đúng category, supplier/material, tổ chức mua hàng và phạm vi plant phù hợp | Không có giá hợp lệ hoặc lấy sai điều kiện |
| Điều kiện giá | Validity, currency, price unit, conversion | Đúng quantity nhưng sai amount |
| Thuế | Tax determination và mã thuế phù hợp scenario | Settlement lỗi hoặc amount gross sai |
| Tồn K | Supplier, plant, storage location, stock type, batch nếu có | Rút sai owner hoặc không đủ tồn khả dụng |
| Account determination | Inventory/consumption, consignment liability và chênh lệch nếu có | Bút toán không phát sinh hoặc sai tài khoản |
| Cost object | Cost center/order được phép và còn hiệu lực | Giá trị tiêu dùng sai nơi chịu phí |
| Kỳ hạch toán | Kỳ MM/FI cần dùng và quy tắc cutoff | Sai kỳ hoặc không post được |
| Role và app | Quyền xem/nhận/rút/settle/payment tách theo thiết kế | Bằng chứng thử không đại diện người dùng thật |

SAP hướng dẫn tạo info record loại Consignment cho supplier/material và tổ chức mua hàng chuẩn của plant trong quy trình được mô tả. Xác minh assignment tổ chức thay vì suy rằng bất kỳ purchasing organization nào có cùng material đều dùng được. [Executing Supplier Consignment and Invoicing Plan Settlements — SAP Learning](https://learning.sap.com/courses/exploring-foundations-of-logistics-invoice-verification-in-sap-s-4hana-cloud-private-edition/executing-supplier-consignment-and-invoicing-plan-settlements).

Đây là checklist cần đọc cấu hình, không phải chỉ dẫn thay đổi production configuration. Khi mapping lab không có account determination hoặc supplier phù hợp, để ca BLOCKED và giao đúng owner xử lý.

### 3.2. Info record không chỉ là một con số giá

Cần giữ ít nhất:

~~~text
Supplier:
Material:
Info category:
Purchasing organization / plant scope:
Currency:
Price:
Price unit:
Order/base UoM và conversion:
Condition validity:
Tax-related data trong scope:
Ngày/giờ và actor thay đổi:
~~~

Ví dụ 1.000.000 VND cho 10 EA tương đương 100.000 VND/EA. Đọc 1.000.000 như giá mỗi EA sẽ làm liability gấp mười dù quantity không sai.

Không suy giá withdrawal từ “giá PO hiện trên màn hình”. Trong luồng consignment chuẩn, giá phục vụ withdrawal nằm trong consignment info record; PO category K không hoạt động như một PO mua stock thông thường có giá và invoice receipt theo GR.

### 3.3. Dữ liệu hiện tại và dữ liệu lịch sử

Một info record hiện có giá 110.000 không tự chứng minh giao dịch tháng trước đã ghi 110.000. Bộ evidence cần có condition validity và giá trị thực tế trong chứng từ đã post.

Đọc theo thứ tự:

1. Điều kiện lẽ ra được chọn tại giao dịch.
2. Dữ liệu đầu vào thực tế của giao dịch.
3. Quantity và amount đã post.
4. Thay đổi điều kiện xảy ra trước hay sau posting.
5. Cách correction/revaluation được hỗ trợ nếu cần.

Không sửa info record rồi giả định withdrawal cũ, settlement cũ và supplier open item đều tự đổi theo.

### 3.4. Tổ chức và supplier là khóa của đối chiếu

Cùng material, plant và storage location có thể có tồn K của nhiều supplier với giá khác nhau. Phải giữ supplier trong khóa kiểm; không phân bổ liability theo tổng số EA của material rồi chia tùy ý.

Khi có batch, split valuation, nhiều currency hoặc nhiều UoM, giữ thêm các chiều đó ở mức chi tiết. Tổng hợp chỉ sau khi đã chuẩn hóa đơn vị và phạm vi.

## 4. Phân loại sự kiện làm và không làm phát sinh nghĩa vụ

### 4.1. Nhận hàng vào K

Trong fixture supplier consignment:

- PO xác định item Consignment.
- GR làm tăng lượng special stock K của supplier.
- Nhận này không định giá; document flow không có accounting follow-on như lúc xuất K hoặc chuyển K sang own stock.

SAP trình bày cách kiểm bằng Material Documents Overview, đọc special stock và document flow thay vì chỉ xem số PO đã nhận. [Carrying out Supplier Consignment Solution Process — SAP Learning](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/carrying-out-supplier-consignment-solution-process_c554392e-3ea6-4018-8a44-fe22c83239b6).

Trong nhiều hệ thống dùng movement 101 với special stock K cho receipt này. Phải xác nhận đúng app, movement và localization của môi trường; không dùng 101 thông thường không K rồi gọi đó là ca consignment.

### 4.2. Di chuyển nội bộ nhưng vẫn là K

Chuyển hàng giữa hai storage locations mà supplier và bản chất tồn K giữ nguyên không phải cùng sự kiện với chuyển sang own stock. Kiểm source/target special stock và owner trên chứng từ.

Một movement có chữ “transfer” trong mô tả chưa đủ. Câu hỏi quyết định là: **hàng còn nằm trong K của supplier sau posting không?**

Các chuyển trạng thái quality/blocked/unrestricted trong K cũng cần đọc đúng scenario và restrictions. Không mặc định rằng mọi bước giải phóng chất lượng đều tạo khoản phải trả. Đồng thời, không dùng việc hàng đã đạt chất lượng để tự thay thế posting withdrawal.

### 4.3. Rút trực tiếp từ K để dùng

Ví dụ phổ biến là goods issue cho cost center với special stock K; trong scenario phù hợp có thể dùng 201 K. Với sản xuất, việc cấp cho order có thể dùng 261 K hoặc cơ chế backflush được thiết kế.

Điểm cần kiểm không chỉ là movement number:

- Special stock K và đúng supplier.
- Cost center/order nhận chi phí.
- Quantity, base UoM và giá dùng.
- Material document, accounting document và liability liên quan.
- Trường hợp backflush: goods movement đã post thành công hay mới có confirmation.

Một production confirmation thành công chưa đủ nếu goods movement bị lỗi và nằm trong xử lý tiếp. Phải nối từ confirmation tới giao dịch vật tư đã post, không lấy số lượng sản xuất làm số lượng withdrawal thay thế.

### 4.4. Chuyển K sang own stock

Chuyển sang tồn thuộc doanh nghiệp làm phát sinh liability dù chưa cấp vật tư cho sản xuất hoặc cost center. Với scenario được SAP mô tả, movement 411 và special stock K là thao tác chuyển consignment sang own stock. [Transferring Consignment Material Into Own Stock — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/c361bd534f22b44ce10000000a174cb4.html?version=6.18.latest).

Điều kiện này quan trọng khi hợp đồng yêu cầu doanh nghiệp tiếp nhận phần hàng còn lại sau một khoảng thời gian. Chưa tiêu hao vật lý không đồng nghĩa chưa có liability, nếu giao dịch chuyển quyền sở hữu đã được thực hiện trong quy trình.

### 4.5. Bảng nhận diện nhanh

| Sự kiện trong scope | Tồn K | Own stock/chi phí | Nghĩa vụ ký gửi |
|---|---:|---|---|
| GR vào K | Tăng | Không định giá receipt K | Chưa tạo do receipt này |
| Chuyển vị trí, vẫn K cùng supplier | Tổng K không đổi | Không biến thành own stock | Không tạo chỉ vì đổi vị trí |
| Goods issue trực tiếp từ K | Giảm | Tăng consumption theo cost object | Tăng theo value withdrawal |
| Chuyển K sang own stock | Giảm | Tăng own inventory theo valuation | Tăng theo value transfer |
| Goods issue từ own stock đã tiếp nhận | Không đổi do GI này | Giảm own stock, tăng consumption | Không tạo lại liability K cho cùng lượng |
| Settlement | Không đổi lượng K | Không phải receipt/consumption mới | Giảm liability K, tăng supplier payable |
| Payment | Không đổi lượng K | Dòng tiền/clearing theo FI | Giảm supplier payable phù hợp |

Bảng là mô hình của case, không thay được chứng từ trong tenant. Reversal, return, price differences và tax được xem riêng ở các phần sau.

## 5. Dòng giá trị kế toán

### 5.1. Dùng nhãn tài khoản theo chức năng

Bài dùng các nhãn:

- **INV:** tồn kho sở hữu của doanh nghiệp.
- **CONS:** tài khoản chi phí/tiêu dùng theo cost object.
- **K-LIAB:** tài khoản nghĩa vụ từ hàng ký gửi.
- **AP:** supplier account/khoản phải trả nhà cung cấp.
- **BANK:** ngân hàng hoặc tài khoản thanh toán theo quy trình.

Đây không phải số G/L hoặc mã account có sẵn. Map vào chart of accounts và automatic account determination thực tế. Trong cấu hình quen thuộc, transaction key KON liên quan consignment liabilities; không dùng tên key thay cho việc đọc tài khoản đã được xác định.

### 5.2. Rút trực tiếp cho tiêu dùng

Với ví dụ 20 EA × 100.000 VND, không thuế và không chênh lệch khác:

~~~text
Nợ CONS theo cost center/order:   2.000.000
    Có K-LIAB:                   2.000.000
~~~

SAP minh họa withdrawal ghi nợ consumption và ghi có consignment liability; lúc settlement, liability đó được kết chuyển sang vendor account. [Posting: Consignment and Pipeline Settlement — SAP Help](https://help.sap.com/docs/PRODUCT_ID/af9ef57f504840d2b81be8667206d485/6d6fb6531de6b64ce10000000a174cb4.html).

Vì vậy, không tìm riêng AP rồi kết luận “ngày rút chưa có nợ”. Bằng chứng ngày rút có thể là K-LIAB, trong khi supplier open item chỉ xuất hiện sau settlement.

### 5.3. Chuyển vào own stock

Với 30 EA × 110.000 VND và fixture valuation phù hợp:

~~~text
Nợ INV:                         3.300.000
    Có K-LIAB:                  3.300.000
~~~

Nếu price control S, giá chuẩn khác giá ký gửi hoặc có điều kiện định giá khác, amount vào inventory và account chênh lệch có thể khác mô hình giản lược. Phải phân biệt value liability theo consignment price với cách phân bổ debit giữa inventory và chênh lệch.

SAP mô tả ảnh hưởng của price control V/S khi consignment price khác material price. Không áp bút toán hai dòng của fixture cho mọi material. [Transfer Posting: From Consignment to Company-Owned Stock — SAP Help](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/a65eb6531de6b64ce10000000a174cb4.html).

### 5.4. Settlement và payment

Trong case không thuế:

~~~text
Settlement cho value X:
Nợ K-LIAB:   X
    Có AP:   X

Payment cho value Y:
Nợ AP:       Y
    Có BANK: Y
~~~

Settlement thay đổi nơi thể hiện nghĩa vụ, không làm phát sinh consumption hoặc transfer quantity lần nữa. Payment là bước tiếp theo; các tài khoản trung gian ngân hàng, payment clearing hoặc clearing documents phụ thuộc quy trình FI thực tế.

Một bản settlement đã tạo nhưng gửi output thất bại vẫn có thể đã có posting. Phải đọc accounting status trước khi retry, tránh hiểu “chưa gửi thông báo” thành “chưa quyết toán”.

### 5.5. Đây không phải GR/IR của PO mua stock thường

Luồng consignment chuẩn không lấy GR K chưa định giá rồi ghi nhận GR/IR như một PO stock thông thường. Tài khoản cần theo dõi là consignment liability ở withdrawal và supplier account ở settlement.

Nếu thấy GR/IR xuất hiện trong ca được gọi là “ký gửi”, kiểm lại item category, special stock, movement, localization và thiết kế. Không tự chuyển tay giữa GR/IR và K-LIAB để làm số dư giống bài.
## 6. Mốc thời gian phải giữ riêng

### 6.1. Không có một “ngày nghĩa vụ” duy nhất cho mọi báo cáo

| Mốc | Dùng để kiểm gì? |
|---|---|
| Ngày sự kiện vật lý | Hàng được rút/chuyển thực tế lúc nào theo nguồn nghiệp vụ |
| Document date | Ngày chứng từ nguồn ghi nhận; cần đọc đúng ý nghĩa field |
| Posting date của withdrawal/transfer | Kỳ mà giao dịch được ghi vào sổ theo posting thực tế |
| Entry date/time | Khi nào người dùng/interface ghi giao dịch vào hệ thống |
| Ngày/giờ chạy settlement | Khi nào xử lý quyết toán |
| Posting/document date của settlement | Kỳ và dữ liệu header của chứng từ settlement |
| Baseline date/due date | Cơ sở điều khoản thanh toán và hạn thanh toán trên item thực tế |
| Ngày payment/clearing | Khi nào xử lý chi trả hoặc bù trừ |

Muốn trả lời “ngày 30/06 đã có nghĩa vụ chưa”, phải nêu đang hỏi sự kiện thực tế, posting trong kỳ tháng 6 hay dữ liệu đã có trên hệ thống tại thời điểm chốt. Ba cách nhìn có thể khác nhau khi posting trễ.

Không tự suy baseline date hoặc due date từ ngày rút hàng. Đọc payment terms và item được tạo bởi settlement; kiểm dữ liệu header thực tế nếu hệ thống có enhancement hoặc quy tắc ngày riêng.

### 6.2. Hai trục cutoff

Một báo cáo cuối tháng cần ít nhất:

~~~text
Posting period/cutoff: giao dịch hạch toán đến hết ngày nào?
Extraction timestamp: dữ liệu được lấy từ hệ thống lúc nào?
~~~

Ví dụ, một withdrawal được nhập ngày 01/07 với posting date 30/06:

- Bản trích xuất lúc 23:00 ngày 30/06 có thể chưa thấy giao dịch vì nó chưa được nhập.
- Bản chạy lại ngày 02/07 lọc posting date đến 30/06 có thể đã thấy.
- Hai báo cáo khác nhau không tự chứng minh hệ thống mất giao dịch; có thể khác thời điểm thu thập dữ liệu.

Phải giữ entry timestamp để giải thích late posting. Không sửa posting date chỉ để khớp báo cáo cũ mà bỏ qua quy trình khóa kỳ.

### 6.3. Sự kiện ngoài hệ thống chưa phải chứng từ đã post

Nếu kho đã lấy 10 EA ngày 30/06 nhưng interface vẫn lỗi, thực tế nghiệp vụ đã phát sinh trong nguồn kho; sổ SAP chưa chắc đã có withdrawal tương ứng.

Bộ kiểm phải nêu gap:

~~~text
Nguồn sự kiện vật lý: 10 EA.
Material document đã post trong SAP: chưa có.
Accounting document liên quan: chưa có.
Owner xử lý: kho/interface và MM–FI theo phạm vi.
Kết luận: chưa đủ bằng chứng hệ thống đã ghi nhận; cần xử lý cutoff được phê duyệt.
~~~

Không tự tạo posting thay để “chứng minh” integration hoạt động. Nếu owner FI cần một quy trình điều chỉnh kỳ, đó là quyết định riêng; phải giữ reference và tránh ghi trùng khi interface được chạy lại.

## 7. Giá hiệu lực tại withdrawal

### 7.1. Ngày nhận K không cố định giá cho toàn bộ tương lai

Trong quy trình được SAP mô tả, withdrawal hoặc transfer được định giá theo consignment info record tại ngày của giao dịch đó. Việc receipt xảy ra trước không biến consignment thành lô stock đã được doanh nghiệp mua theo giá receipt. [Exploring the Supplier Consignment (2LG) Scenario — SAP Learning](https://learning.sap.com/courses/handling-special-stocks-and-physical-inventory-in-sap-s-4hana-cloud-public-edition/exploring-the-supplier-consignment-2lg-scenario_f7d023c2-e7c4-4af1-aaed-084fd946e5fa).

Ví dụ giá của case:

~~~text
01/06/2027–15/06/2027: 100.000 VND / 1 EA.
Từ 16/06/2027:         110.000 VND / 1 EA.
~~~

Nhận 100 EA ngày 05/06 không có nghĩa 100 EA đó đã có khoản nợ 10.000.000. Nếu rút 20 EA ngày 10/06 và chuyển own 30 EA ngày 18/06, hai lần dùng hai mức giá trong fixture.

### 7.2. Kiểm ngày dùng để định giá trong tenant

Khi giao dịch có document date, posting date và entry date khác nhau, không đoán từ nhãn ngày trên file Excel. Cần kiểm cách scenario/app xác định ngày liên quan, condition validity và amount thực tế đã post.

Thiết kế ca biên:

1. Có điều kiện trước và sau ngày đổi giá, không chồng lấn trong fixture.
2. Post hai giao dịch nhỏ ở hai phía của mốc.
3. Đọc material document và accounting amount của từng giao dịch.
4. Thêm ca entry trễ nếu đó là yêu cầu thật.
5. Giải thích price date được dùng bằng chứng từ/configuration, không bằng số tổng sau settlement.

Nếu tenant chọn giá khác expected, ghi actual và các ngày/conditions; chưa sửa giá master trước khi lưu evidence gốc.

### 7.3. Settlement sau không mặc định dùng giá mới nhất để định lại tất cả

Một settlement ngày 02/07 có thể chứa các withdrawal tháng 6 với giá trị khác nhau. Trong case, expected là cộng giá trị đã phát sinh của các withdrawal được chọn; không lấy toàn bộ quantity nhân giá 110.000 chỉ vì đó là giá hiện tại.

Đổi info record sau khi withdrawal đã post không phải bằng chứng rằng chứng từ gốc được tự định giá lại. Nếu nghiệp vụ cần sửa giá hồi tố, xác định phương pháp correction/revaluation được hỗ trợ, scope và approval riêng. Không nhập thêm quantity giả để bù chênh lệch tiền.

### 7.4. Điều kiện giá và thuế cần hai đường đối chiếu

Case chính bỏ thuế để thấy rõ principal liability. Khi bật thuế, cần thêm:

- Tax code/thuế suất, validity và basis.
- Giá trị net, tax, gross theo chứng từ settlement.
- Nguồn mã thuế tại withdrawal và settlement.
- Khác biệt do country/deployment/release.
- Tài khoản thuế và điều kiện được phép.

Không khẳng định mọi tenant luôn đọc lại tax code hiện tại từ info record. Với Public Cloud, SAP có KBA mô tả ưu tiên tax code đã ghi cùng dữ liệu withdrawal trước khi fallback sang info record. [KBA 3458468 — Wrong tax code during Consignment Settlement](https://userapps.support.sap.com/sap/support/knowledge/en/3458468).

KBA này là lý do cần truy nguồn mã thuế, không phải chỉ dẫn sửa bảng backend. Không dùng quyền kỹ thuật để update trực tiếp dữ liệu settlement.

## 8. Case K12: dữ kiện tự chứa

### 8.1. Mục đích và phạm vi

Case chính chứng minh cả ba điểm:

1. GR K và di chuyển K nội bộ không tạo liability mua hàng trong fixture.
2. Rút trực tiếp và chuyển sang own stock đều tạo K-LIAB tại giao dịch.
3. Settlement và payment không được tính thêm một lần nghĩa vụ đã ghi ở withdrawal.

Đây là dữ liệu giả lập. Không có PRACTICE_CONTEXT riêng được cung cấp; các mã dưới đây chỉ là nhãn học tập, không đại diện dữ liệu đã tồn tại.

### 8.2. Tổ chức, master và giả định

| Dữ kiện | Giá trị case |
|---|---|
| Company code | C812 |
| Plant | P812 |
| Standard purchasing organization được map | O812 |
| Storage locations thử | K01 và K02 |
| Supplier chính | SUP-A12 |
| Material | MAT-K12 |
| Base UoM và price unit | EA; giá cho 1 EA |
| Currency | VND |
| Price control nhánh chính | V, đủ điều kiện định giá theo fixture |
| Tồn đầu kỳ K và own | 0 EA |
| Thuế, freight, FX, discount | Không xét trong nhánh chính |
| Cost center cho rút trực tiếp | CC-K12 |
| Cost center nhận own issue sau đó | CC-O12 |
| Negative stock, stock issue khác | Không có |
| Reversal/return | Không có trong nhánh chính |
| Số dư đầu kỳ K-LIAB và AP cho case | 0 |
| Payment trước ngày 03/07 | Không có |
| Kỳ thử | Tháng 6 và tháng 7/2027, được phép trong môi trường thử |
| Ngày chứng từ và posting của từng event | Trùng ngày event, trừ nhánh late posting |
| Ngày giờ quan sát | Nêu tại từng checkpoint |

Price conditions:

| Validity | Net price |
|---|---:|
| 01/06/2027 đến hết 15/06/2027 | 100.000 VND/EA |
| Từ 16/06/2027 trong cửa sổ case | 110.000 VND/EA |

Giả định V giúp minh họa 30 EA own stock nhận ở tổng value 3.300.000. Nếu material thật có own stock đầu kỳ, average price khác hoặc điều kiện valuation khác, phải lập expected khác trước khi chạy. Không sử dụng balance của một material đang có giao dịch không kiểm soát rồi coi đó là cùng fixture.

### 8.3. Các actor là nhãn vai trò

| Actor lab | Nhiệm vụ |
|---|---|
| BUY-K12 | Kiểm PO Consignment và info record theo quyền |
| WH-K12 | Nhận/di chuyển/rút hàng trong scope |
| PP-K12 | Cấp cho sản xuất nếu mở rộng order/backflush |
| AP-K12 | Xem và thực hiện settlement thử theo quyền |
| FI-K12 | Đọc bút toán, supplier items, payment/clearing |
| CTRL-K12 | Đối chiếu lượng, chi phí, kỳ và evidence |
| CFG-K12 | Xác minh configuration được giao; không thay vai người dùng nghiệp vụ |

Không coi nhãn này là account đã tồn tại. Map người dùng thử và scope tổ chức trước thực hành. Payment chỉ thực hiện trong môi trường thử và phạm vi được giao; bài tính tay không yêu cầu tạo lệnh ngân hàng thật.

### 8.4. Chuỗi sự kiện chính

| Mã case | Ngày | Sự kiện |
|---|---|---|
| R1 | 05/06/2027 | Nhận 100 EA MAT-K12 vào K của SUP-A12 tại K01 |
| T1 | 06/06/2027 | Chuyển 10 EA K từ K01 sang K02, vẫn K cùng supplier |
| W1 | 10/06/2027 | Rút 20 EA trực tiếp từ K01 cho CC-K12 |
| W2 | 18/06/2027 | Chuyển 30 EA từ K01 sang own stock tại K01 |
| O1 | 20/06/2027 | Xuất 10 EA từ own stock cho CC-O12 |
| S1 | 25/06/2027 | Settlement chỉ W1, net value 2.000.000 |
| C1 | 30/06/2027 | Chụp checkpoint cuối tháng |
| S2 | 02/07/2027 | Settlement W2, net value 3.300.000 |
| P1 | 03/07/2027 | Thanh toán thử 2.000.000 cho phần AP từ S1 |

Các mã R1/W1/S1 là nhãn tham chiếu của bài. Khi thực hành, lưu material document/year/item, FI document/company/year và settlement references thật.

## 9. Theo dõi từng checkpoint của case chính

### 9.1. Sau R1: có hàng nhưng chưa có nghĩa vụ do receipt K

Expected:

~~~text
K01 / K / SUP-A12: 100 EA.
K02 / K / SUP-A12:   0 EA.
Own stock:           0 EA.
K-LIAB:                     0.
AP:                         0.
Inventory value doanh nghiệp từ R1: 0.
~~~

Bằng chứng cần có là material document có quantity 100 EA, đúng supplier và K. Kiểm document flow của receipt để thấy receipt không định giá trong fixture.

Không lấy giá info record 100.000 rồi ghi rằng đã phát sinh 10.000.000 liability ở R1. Đó chỉ là phép nhân tham khảo nếu toàn lượng được rút ở mức giá ấy, không phải posting đã xảy ra.

Nếu R1 tạo FI theo kiểu mua stock thường, đây là tín hiệu phải kiểm lại classification/scenario; không tiếp tục cả case rồi dùng settlement sửa hậu quả.

### 9.2. Sau T1: vị trí đổi, tổng nghĩa vụ không đổi

Expected:

~~~text
K01 / K / SUP-A12: 90 EA.
K02 / K / SUP-A12: 10 EA.
Tổng K:           100 EA.
Own stock:          0 EA.
K-LIAB và AP từ case: 0.
~~~

Giữ cả source và target stock classification. Một dòng export “transfer 10” thiếu source/target owner không đủ chứng minh đây là T1.

### 9.3. Sau W1: nghĩa vụ đầu tiên xuất hiện

W1 rút 20 EA vào ngày 10/06:

~~~text
20 EA × 100.000 = 2.000.000 VND.

Nợ CONS / CC-K12:   2.000.000
    Có K-LIAB:     2.000.000
~~~

Lượng còn:

~~~text
K01: 70 EA.
K02: 10 EA.
Tổng K: 80 EA.
Own: 0 EA.
~~~

Checkpoint quan trọng: AP vẫn 0 trước settlement, nhưng K-LIAB đã có credit 2.000.000. Câu trả lời đúng là “đã có nghĩa vụ ký gửi, chưa chuyển thành supplier open item của settlement”, thay vì “chưa nợ vì chưa có invoice”.

Không yêu cầu user tạo invoice PO thông thường cho 20 EA này. Nguồn cần quyết toán là withdrawal được hỗ trợ trong quy trình consignment.

### 9.4. Sau W2: chưa tiêu dùng nhưng đã nhận sở hữu

W2 chuyển 30 EA ngày 18/06, áp giá 110.000:

~~~text
30 EA × 110.000 = 3.300.000 VND.

Nợ INV:           3.300.000
    Có K-LIAB:    3.300.000
~~~

Checkpoint:

| Chỉ tiêu | Expected |
|---|---:|
| K01 | 40 EA |
| K02 | 10 EA |
| Tổng K | 50 EA |
| Own quantity | 30 EA |
| Own inventory value | 3.300.000 |
| Consumption CC-K12 | 2.000.000 |
| K-LIAB credit lũy kế | 5.300.000 |
| AP trước settlement | 0 |

Tổng lượng vật lý ở cơ sở là 80 EA: 50 K và 30 own. Chênh 20 EA so với receipt 100 chính là lượng đã rút trực tiếp W1. Không ghi “còn 80 EA ký gửi”; 30 EA đã chuyển sang own.

### 9.5. Sau O1: tiêu dùng own không phát sinh K-LIAB lần nữa

Xuất 10 EA own, fixture giá own 110.000:

~~~text
Nợ CONS / CC-O12:  1.100.000
    Có INV:       1.100.000
~~~

Sau O1:

- K vẫn 50 EA.
- Own còn 20 EA, value 2.200.000.
- Consumption tổng 3.100.000: CC-K12 là 2.000.000; CC-O12 là 1.100.000.
- K-LIAB vẫn credit 5.300.000 trước S1.
- AP vẫn 0 trước S1.

Sai lầm cần phát hiện là tạo thêm credit K-LIAB 1.100.000 vì gọi O1 là “rút dùng hàng ký gửi lần nữa”. Nguồn O1 là own stock; nghĩa vụ cho 30 EA đã xuất hiện ở W2.

### 9.6. Sau S1 và tại C1 cuối tháng

S1 quyết toán riêng W1:

~~~text
Nợ K-LIAB:  2.000.000
    Có AP:  2.000.000
~~~

Tại C1 ngày 30/06, không có event khác:

| Chỉ tiêu | Expected |
|---|---:|
| Tổng K | 50 EA |
| Own | 20 EA |
| Own inventory value | 2.200.000 |
| Consumption tổng | 3.100.000 |
| K-LIAB credit chưa quyết toán | 3.300.000 |
| AP credit chưa thanh toán | 2.000.000 |
| Tổng principal còn phải xử lý | 5.300.000 |

Có hai phần nghĩa vụ ở hai nơi. Nếu báo cáo AP chỉ có 2.000.000, báo cáo đó không bao gồm 3.300.000 K-LIAB của W2 chưa settlement. Nếu báo cáo tất cả withdrawals là 5.300.000, không cộng thêm AP 2.000.000 vào đó để ra 7.300.000.

### 9.7. Sau S2 ngày 02/07

~~~text
Nợ K-LIAB:  3.300.000
    Có AP:  3.300.000
~~~

Expected:

- K-LIAB của case về 0.
- AP chưa trả là 5.300.000.
- Stock quantities và consumption không đổi do S2.
- W1, W2 đều đã settlement với reference tương ứng.
- Nghĩa vụ W2 đã phát sinh từ tháng 6; settlement tháng 7 không biến W2 thành một lần rút hàng tháng 7.

Nếu chỉ xem posting của AP theo tháng, phần 3.300.000 xuất hiện ở tháng 7. Để giải thích nghĩa vụ tại 30/06, cần thêm K-LIAB tháng 6; không dịch ngày W2 theo ngày AP.

### 9.8. Sau P1 ngày 03/07

Trong mô hình payment rút gọn:

~~~text
Nợ AP:       2.000.000
    Có BANK: 2.000.000
~~~

Expected:

~~~text
K-LIAB:                  0.
AP còn chưa thanh toán:  3.300.000 credit.
Payment đã thực hiện:    2.000.000.
Tổng principal do W1+W2:  5.300.000.
~~~

Lưu payment/clearing references thực tế, không coi một payment proposal là bằng chứng tiền đã hạch toán. Các tài khoản bank clearing có thể làm document flow dài hơn ví dụ hai dòng.

## 10. Công thức đối chiếu tại cùng cutoff

### 10.1. Lượng K theo owner

~~~text
K cuối
  = K đầu
  + receipt vào K
  + các nhận/hoàn trả hợp lệ vào K
  - direct withdrawal từ K
  - transfer K sang own
  - return K chưa rút về supplier
  ± các điều chỉnh K trong scope.

Chuyển location nhưng vẫn K cùng owner:
  tổng K không đổi; chỉ đổi phân bố theo location.
~~~

Với case chính:

~~~text
Tổng K =0 +100 -20 -30 = 50 EA.
K01 = 100 -10 -20 -30 = 40 EA.
K02 = 10 EA.
~~~

Không trừ O1 khỏi K lần nữa vì O1 lấy từ own stock.

### 10.2. Lượng và giá trị own stock

~~~text
Own quantity cuối =0 +30 -10 = 20 EA.
Own value cuối =0 +3.300.000 -1.100.000 = 2.200.000.
~~~

Công thức value này dựa trên fixture V, không có tồn/giao dịch khác. Đừng dùng nó để ép material có giá chuẩn hoặc nhiều lớp định giá ra cùng amount.

### 10.3. Liability và payable

Dùng số dương để biểu diễn số dư credit trong bảng dưới:

~~~text
K-LIAB cuối
  = K-LIAB đầu
  + value các withdrawal/own transfer hợp lệ
  - value reversal/return làm giảm nghĩa vụ
  - principal đã chuyển sang AP qua settlement.

AP cuối
  = AP đầu
  + gross payable do settlement
  - credit/adjustment AP hợp lệ
  - payment/clearing làm giảm payable.
~~~

Case chính không thuế nên principal và gross settlement bằng nhau. Với thuế, không cộng net K-LIAB với gross AP rồi đối chiếu vào một chỉ tiêu net không giải thích; cần thêm bridge tax và các phần khác.

### 10.4. Bảng tiến trình không cộng dồn các số dư

| Checkpoint | K EA | Own EA | Inventory value | Consumption lũy kế | K-LIAB credit | AP credit |
|---|---:|---:|---:|---:|---:|---:|
| Đầu case | 0 | 0 | 0 | 0 | 0 | 0 |
| Sau R1 | 100 | 0 | 0 | 0 | 0 | 0 |
| Sau T1 | 100 | 0 | 0 | 0 | 0 | 0 |
| Sau W1 | 80 | 0 | 0 | 2.000.000 | 2.000.000 | 0 |
| Sau W2 | 50 | 30 | 3.300.000 | 2.000.000 | 5.300.000 | 0 |
| Sau O1 | 50 | 20 | 2.200.000 | 3.100.000 | 5.300.000 | 0 |
| Sau S1 / C1 | 50 | 20 | 2.200.000 | 3.100.000 | 3.300.000 | 2.000.000 |
| Sau S2 | 50 | 20 | 2.200.000 | 3.100.000 | 0 | 5.300.000 |
| Sau P1 | 50 | 20 | 2.200.000 | 3.100.000 | 0 | 3.300.000 |

Mỗi hàng là snapshot sau event. Không cộng cột K-LIAB của mọi hàng để tính nghĩa vụ; làm vậy sẽ đếm cùng khoản nhiều lần.

### 10.5. Kiểm tổng giá trị của case trước payment

Tại C1:

~~~text
Inventory own còn:             2.200.000
Consumption lũy kế:            3.100.000
Tổng debit trong fixture:      5.300.000

K-LIAB chưa settlement:        3.300.000
AP đã settlement chưa trả:     2.000.000
Tổng credit nghĩa vụ:          5.300.000
~~~

Đây là bridge trong phạm vi không thuế, không số dư đầu kỳ và không event khác. Nó giúp phát hiện cộng trùng S1, bỏ W2 hoặc ghi O1 thành withdrawal K thứ hai; không thay thế trial balance của toàn company.

## 11. Nhánh cutoff: nhập trễ sau ngày rút

### 11.1. Nhánh độc lập LATE

Bắt đầu từ trạng thái độc lập có 100 EA K của SUP-A12, chưa withdrawal/settlement. Không cộng nhánh này vào R1–P1 của case chính.

- Ngày 30/06/2027 lúc 16:00: kho thực tế rút 20 EA K cho CC-K12.
- Giá fixture tại ngày rút/posting cần dùng: 110.000 VND/EA.
- Lúc 23:00 ngày 30/06: interface chưa ghi thành công.
- Ngày 01/07 lúc 09:00: owner xử lý thành công, dùng posting date 30/06 theo quy trình kỳ được phép.
- Document date: 30/06; entry timestamp: 01/07 lúc 09:00.
- Không tax/payment hoặc giao dịch khác.

### 11.2. Hai bản quan sát

| Quan sát | Kết quả expected |
|---|---|
| Snapshot hệ thống 30/06 lúc 23:00 | Chưa có material/FI document của 20 EA này |
| Nguồn kho tại cùng lúc | Có sự kiện rút 20 EA cần đối chiếu |
| Báo cáo chạy lại 01/07 sau 09:00, lọc posting date đến 30/06 | Có withdrawal 20 EA/2.200.000 trong kỳ tháng 6 |
| Entry date/time của giao dịch | Tháng 7, dùng giải thích nhập trễ |

Bộ nghiệm thu phải ghi cả lỗi interface và cách xử lý. Không đánh PASS tại snapshot đầu chỉ vì giao dịch cuối cùng đã post; cần chứng minh độ trễ đã được phát hiện và xử lý đúng kiểm soát cutoff.

### 11.3. Nếu không được post vào kỳ cũ

Không mở kỳ hoặc backdate tự động để làm bài giống fixture. Owner phải xác định cách ghi nhận được phép và bridge giữa nguồn kho, MM, FI và báo cáo kỳ.

Khi chưa có quyết định, trạng thái là BLOCKED cho phần hạch toán vào kỳ cũ. Vẫn có thể báo rõ sự kiện vật lý, quantity, giá trị dự kiến và trạng thái chưa ghi; đó là phát hiện hữu ích, không phải lý do giấu giao dịch khỏi báo cáo ngoại lệ.

Không thay ngày rút thực tế trên nguồn kho để làm ba ngày trùng nhau.
## 12. Kiểm chứng settlement đúng nguồn, đúng phạm vi

### 12.1. Dùng công cụ của quy trình consignment

Trong hệ thống hỗ trợ SAP GUI có thể gặp MRKO; trong Fiori/deployment khác dùng app consignment and pipeline settlement tương ứng. Tên app, khả năng chạy job và tham số phụ thuộc release.

SAP hướng dẫn dùng công cụ này để xem các withdrawal đã/chưa settlement và quyết toán phần chưa settlement. Các tiêu chí có thể gồm company code, plant, supplier, material, ngày của withdrawal và material document. [Performing the Process of Vendor Consignment — SAP Learning](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-vendor-consignment).

Không mặc định mọi ô ngày trên selection screen là ngày posting mới của settlement. Có ô dùng để lọc **chứng từ nguồn**. Đọc trợ giúp field và kiểm header chứng từ được tạo để biết posting date thật.

### 12.2. Display trước, post sau trong môi trường thử

Một vòng kiểm settlement:

1. Chọn company/plant/supplier/material và source documents của nhánh.
2. Chọn đúng consignment; không vô tình bao gồm pipeline nếu ngoài scope.
3. Xem danh sách chưa settlement bằng chế độ display được hỗ trợ.
4. Đối chiếu quantity/value từng withdrawal và các reversal/return.
5. Chốt danh sách sẽ xử lý, expected principal và tax nếu có.
6. Thực hiện settlement trong môi trường thử theo role được giao.
7. Đọc kết quả từng nguồn, FI document và supplier items.
8. Chạy lại display để phân biệt đã/chưa settlement.
9. Kiểm thông báo/bản statement đến test destination nếu nằm trong scope.

Nếu app không có simulation/test mode cho bước post, không tự gọi chế độ display là simulation của posting. Display xác nhận tập dữ liệu nhìn thấy; posting vẫn có thể lỗi ở account determination, tax, kỳ hoặc dữ liệu supplier.

### 12.3. Settlement theo withdrawal, không theo receipt còn trong K

R1 nhận 100 EA nhưng chỉ W1 20 EA và W2 30 EA đã tạo nghĩa vụ trong case. S1/S2 quyết toán 50 EA đã rút/chuyển, không quyết toán 50 EA còn K.

Không dùng receipt PO quantity làm cơ sở quyết toán toàn bộ. Mặt khác, W2 phải được tính dù chưa tiêu dùng hết own stock. Nếu chỉ lấy direct consumption W1, sẽ bỏ 3.300.000 liability đã phát sinh khi chuyển quyền sở hữu.

### 12.4. S1 chỉ chứa W1

Expected trước S1:

~~~text
W1: 20 EA, value 2.000.000, chưa settlement.
W2: 30 EA, value 3.300.000, chưa settlement.
~~~

Selection và thao tác S1 cần giới hạn đúng W1 trong cách công cụ hỗ trợ. Nếu deployment chỉ hỗ trợ tập xử lý khác, thiết kế lại fixture/selection trước khi post; không giả định chỉ đánh dấu trong bảng Excel sẽ giới hạn hệ thống.

Expected sau S1:

~~~text
W1: đã settlement, reference S1 thật.
W2: chưa settlement.
K-LIAB credit còn 3.300.000.
AP credit 2.000.000.
~~~

Một job báo “completed” chưa chứng minh cả W1/W2 đạt. Đọc logs và source status ở mức item cần kiểm.

### 12.5. Chạy lại không được tạo khoản phải trả trùng

Sau S1, dùng lại scope W1 trong chế độ phù hợp:

- Hệ thống phải thể hiện W1 đã settlement.
- Khi xử lý tập chưa settlement, W1 không tạo thêm cùng một principal payable.
- Nếu có credit/correction mới hợp lệ, phải có source mới và reference riêng.
- Không dùng số lần chạy job để nhân tổng withdrawal value.

Trong bài, expected re-run W1 không làm AP từ 2.000.000 thành 4.000.000. Nếu quan sát AP tăng, giữ evidence request, logs, source IDs và documents; kiểm có source trùng, mapping trùng hay người dùng đã post thêm bằng luồng khác.

### 12.6. Statement, supplier invoice và payment không thay thế nhau

Settlement có thể tạo thông báo để gửi nhà cung cấp theo output configuration. Trạng thái truyền thông và trạng thái hạch toán là hai đường kiểm khác nhau.

Một supplier gửi thêm bảng kê hoặc invoice cho cùng lượng không phải lý do tự post lần nữa. Với Public Cloud, SAP nêu rõ không dùng Manage Supplier Invoices để thay quy trình settlement ký gửi được hỗ trợ. [KBA 3762417 — Cannot Use Manage Supplier Invoices to Settle Consignment Consumption](https://userapps.support.sap.com/sap/support/knowledge/en/3762417).

Nếu tài liệu nhà cung cấp khác số lượng/giá, mở chênh lệch để đối chiếu agreement, withdrawal và settlement; không ghi thêm payable chỉ để “có số hóa đơn nhà cung cấp”. Yêu cầu địa phương về chứng từ được xử lý theo thiết kế riêng, vẫn cần kiểm tránh trùng nghĩa vụ.

Payment terms, due date, payment block và payment proposal cần đọc từ dữ liệu thực tế. Một item chưa đến hạn vẫn là khoản phải trả; một item đã đến hạn chưa chắc đã được trả.

## 13. Reversal, hoàn nhập và trả hàng

### 13.1. Ba việc khác bản chất

| Tình huống | Bản chất kiểm | Không thay thế bằng |
|---|---|---|
| Giao dịch withdrawal đã post sai | Sửa/đảo theo reference và quy trình được phép | Xóa dòng report |
| Hàng K chưa rút được trả về supplier | Giảm hàng ký gửi đang giữ hộ | Credit cho khoản nợ chưa từng tạo chỉ do receipt |
| Hàng đã thành own hoặc đã tiêu dùng cần trả/correct | Có ảnh hưởng sở hữu, valuation và có thể đã settlement/payment | Một movement trả K không xét history |

“Trả hàng” trong ngôn ngữ kho có thể chỉ ba việc trên. Trước thao tác, cần biết hàng đang ghi K hay own, direct consumption hay transfer, có source invoice/settlement/payment gì.

### 13.2. Nhánh REV-BEFORE: đảo trước settlement

Nhánh độc lập, không dùng O1 hoặc S1 của case chính:

- Nhận 100 EA K của SUP-A12.
- Chuyển 30 EA sang own ngày 18/06 ở giá 110.000, value 3.300.000.
- Chưa tiêu dùng own, chưa settlement, chưa payment.
- Giao dịch chuyển bị xác định là nhập nhầm và được phép đảo toàn bộ theo reference.
- Thực hiện reversal được hỗ trợ; trong luồng tương ứng có thể thấy movement 412 K đối ứng 411 K.

Expected theo fixture:

~~~text
Sau transfer:
K 70 EA; own 30 EA; INV 3.300.000; K-LIAB credit 3.300.000.

Sau reversal đầy đủ:
K 100 EA; own 0 EA; INV 0; K-LIAB net 0.
AP 0 vì chưa settlement.
~~~

History vẫn phải giữ transfer gốc và reversal. Net bằng 0 không có nghĩa chưa từng xảy ra giao dịch.

Không khẳng định danh sách chưa settlement sẽ hoàn toàn rỗng: cách công cụ trình bày cặp nguồn/reversal và xử lý net-zero cần đọc trong tenant. Tiêu chí kế toán của nhánh là không còn principal payable ròng từ cặp đã đảo và không bị tạo trùng khi xử lý.

### 13.3. Nhánh REV-AFTER: đảo nguồn đã settlement

Dùng clone độc lập của REV-BEFORE, nhưng settlement 3.300.000 đã hoàn tất trước reversal. Không payment và không own consumption.

Ngay sau transfer và settlement:

~~~text
K 70 EA; own 30 EA; INV 3.300.000.
K-LIAB 0; AP credit 3.300.000.
~~~

Nếu reversal nguồn được phép và post đúng fixture:

~~~text
Nợ K-LIAB: 3.300.000
    Có INV: 3.300.000

K 100 EA; own 0 EA.
K-LIAB debit 3.300.000.
AP vẫn credit 3.300.000 cho đến correction/settlement tương ứng.
~~~

Một số dư debit ở K-LIAB tại thời điểm trung gian này cần được giải thích bằng reversal chưa được settlement, không tự xóa bằng posting tay.

SAP Support mô tả phương án đảo material document rồi settlement reversal để tạo credit, sau đó clearing các chứng từ FI liên quan. Cần kiểm SAP Note/quy trình áp dụng cho release và dependencies trước khi làm. [Reversal of the consignment invoice — SAP Support answer](https://community.sap.com/t5/enterprise-resource-planning-q-a/reversal-of-the-consignment-invoice/qaq-p/13678849).

Trong fixture, correction settlement tương ứng có tác động ròng:

~~~text
Nợ AP:       3.300.000
    Có K-LIAB:3.300.000

K-LIAB net 0.
AP net 0 trước/hoặc sau clearing phù hợp.
~~~

Net AP bằng 0 không tự chứng minh hai open items đã được clear. Ghi clearing status/reference riêng.

Không mặc định dùng MR8M hoặc direct FI reversal cho mọi settlement document. Loại chứng từ và hạn chế phải được kiểm trong đúng sản phẩm; các cách gọi “invoice” trên app không bảo đảm có cùng cancellation flow với một MM invoice thông thường.

### 13.4. Trường hợp đã tiêu dùng hoặc đã trả tiền

Nếu own stock đã được xuất cho sản xuất/cost center, reversal transfer có thể thiếu stock hoặc không phản ánh đúng thực tế. Không tạo receipt giả để lấy đủ lượng rồi đảo.

Nếu AP đã được thanh toán, một credit correction không tự tạo cash refund. Cần quyết định xử lý payment/credit/offset theo FI, giữ audit và owner. Bài không yêu cầu tự cancel payment hoặc mở kỳ đã đóng.

Quy trình correction phải xét:

1. Tồn còn lại và trạng thái chất lượng/warehouse.
2. Cost object và các giao dịch sau withdrawal.
3. Settlement status của nguồn.
4. Payment/clearing status.
5. Kỳ được phép và ngày correction.
6. Giá trị cần đảo theo reference, không chỉ current info price.
7. Phần giao tiếp với supplier trong scope thử.

### 13.5. Nhánh RETURN-K: trả hàng chưa rút

Nhánh độc lập:

- Nhận 100 EA K.
- Chưa direct withdrawal, chưa own transfer.
- Trả 15 EA đang K về supplier bằng quy trình return được phép.
- Không có event khác.

Expected:

~~~text
Tồn K còn 85 EA.
Own 0 EA.
K-LIAB 0.
AP 0.
~~~

Không tạo credit AP 1.500.000 chỉ vì lấy 15 EA nhân giá 100.000; receipt K trước đó không tạo payable trong fixture. Nếu có chi phí/phạt hoặc điều khoản khác, đó là nhánh khác với dữ kiện và posting riêng.

Movement return cần đúng reference, stock và scenario. Không đưa một movement type duy nhất làm công thức cho mọi localization hay app.

## 14. Những biến thể cần giữ ngoài phép tính chính

### 14.1. Nhiều supplier cùng material

Nhánh OWNER độc lập:

| Dữ kiện | SUP-A12 | SUP-B12 |
|---|---:|---:|
| Tồn K đầu nhánh | 50 EA | 50 EA |
| Giá hợp lệ | 100.000/EA | 120.000/EA |
| Direct withdrawal | 10 EA | 0 EA |

Expected:

~~~text
K của A còn 40 EA; K của B còn 50 EA.
Consumption 1.000.000.
K-LIAB của nguồn A1.000.000.
Không tạo nghĩa vụ 1.200.000 cho B.
~~~

Nếu source transaction ghi sai supplier, lượng tổng material giảm đúng 10 EA vẫn không làm ca đạt. Cần correction đúng owner và settlement reference.

### 14.2. Sản xuất/backflush

Có thể mở rộng direct issue vào production order, nhưng fixture phải có order, component, special stock/source determination, quantity và posting behavior.

Điểm kiểm:

- Reservation/component cho biết nguồn dự kiến; chứng từ post cho biết nguồn thật.
- Confirmation quantity không tự thay cho component goods issue.
- Hàng K bị rút thành công mới có source liability tương ứng.
- Error queue/reprocessing có thể làm entry xảy ra trễ.
- Khi retry, không post thêm manual issue rồi để backflush chạy lại cùng lượng.

Không tính nghĩa vụ bằng finished quantity × BOM quantity rồi bỏ qua goods movement thực tế và scrap/variance.

### 14.3. Quality, batch và warehouse management

Tồn K có thể có stock type và batch. Tồn tổng đủ nhưng unrestricted usable không đủ vẫn có thể không rút được theo scenario.

Nếu có EWM hoặc một công cụ warehouse khác, phải phân biệt warehouse task/confirmation với material document và FI posting trong hệ thống quản lý sổ. Một task đã hoàn tất không tự chứng minh liability đã được ghi.

Không đổi stock type hoặc bỏ special stock K để vượt lỗi kiểm soát. Owner phải xác định giao dịch được phép và mapping đúng.

### 14.4. Price control S và chênh lệch

Nhánh S cần giá chuẩn, giá ký gửi, quantity và tài khoản chênh lệch cụ thể. Không chỉ đổi nhãn V thành S trong case chính mà giữ nguyên mọi bút toán.

Ví dụ kế hoạch kiểm cho transfer 10 EA:

~~~text
Consignment price: 110.000/EA.
Standard price fixture: 100.000/EA.
Liability principal expected: 1.100.000.
Inventory debit và chênh lệch: đọc theo valuation/account determination.
~~~

Mục tiêu là tổng debit và credit cân, liability theo đúng source price và chênh lệch vào đúng account được cấu hình. Không quy mọi chênh lệch vào cost center của withdrawal nếu thực tế transfer chưa có consumption.

### 14.5. Thuế, FX và giá hồi tố

Khi cần mở rộng:

| Biến thể | Bổ sung trước khi tính |
|---|---|
| Thuế | Tax code, basis, rate, posting rule, net/gross và local requirements |
| Ngoại tệ | Transaction/local currency, tỷ giá và ngày áp dụng, rounding |
| Price unit khác 1 | Giá cho bao nhiêu đơn vị, UoM conversion |
| Giá hồi tố | Agreement, validity, nguồn cần sửa và correction procedure |
| Partial reversal | Quantity được phép, reference, cách hệ thống phân bổ value |
| Supplier credit sau payment | Credit/payment/clearing state và quyết định xử lý |

Thiếu các dữ kiện đó thì chưa kết luận amount gross, local currency hoặc tài khoản cuối. Có thể tiếp tục kiểm lượng và source status trong phạm vi không phụ thuộc dữ kiện còn thiếu.

## 15. Quy trình thu thập bằng chứng MM–FI

### 15.1. Khóa của hồ sơ kiểm

Không nối chỉ bằng material hoặc số tiền. Bộ reference nên chứa:

~~~text
Company code / fiscal year / FI document / FI item.
Material document / year / item.
Material / plant / storage location.
Special stock / supplier / batch nếu có.
Movement type / source và target stock.
Document date / posting date / entry timestamp.
Settlement reference và source link.
Currency / UoM / quantity / net value / tax / gross.
Cost center/order hoặc account assignment.
User/interface và trạng thái xử lý.
~~~

Nếu cùng số material document có thể xuất hiện ở các năm khác nhau, giữ year. Nếu settlement gộp nhiều withdrawals, không nhân supplier payable lên từng nguồn rồi cộng lại.

### 15.2. Gói evidence tối thiểu

| Mã nhãn học tập | Nội dung |
|---|---|
| E-MASTER | Info category, scope tổ chức, giá/price unit/validity, các giả định |
| E-STOCK0 | Tồn đầu theo supplier/location/stock type và own stock |
| E-GR | Receipt K và document flow của receipt |
| E-WD | Withdrawal/transfer source, quantity/value/date/supplier |
| E-FI-WD | Accounting document tại withdrawal/transfer |
| E-SET0 | Danh sách source trước settlement |
| E-SET1 | Kết quả settlement, source status và FI/supplier items |
| E-PAY | Payment/clearing evidence nếu nằm trong scope |
| E-CUTOFF | Posting cutoff và extraction timestamp |
| E-RECON | Bridge lượng, value, K-LIAB/AP và ngoại lệ |
| E-CORR | Original/reversal/correction references nếu có |

Các mã E-* chỉ giúp tổ chức bằng chứng, không phải SAP object types. Che dữ liệu nhạy cảm khi chia sẻ; môi trường thử của bài dùng dữ liệu giả lập.

### 15.3. Trình tự thực hành theo role

**Bước A — Đóng băng fixture.** Ghi release/deployment, app/transaction, master, kỳ và số dư đầu. Kiểm không có user/interface khác tạo giao dịch ngoài scope.

**Bước B — Nhận và phân loại.** WH-K12 post R1/T1 trong môi trường thử. CTRL-K12 đọc lượng K theo supplier/location; FI-K12 kiểm receipt không tạo giá trị inventory/liability trong fixture.

**Bước C — Rút/chuyển.** Post W1/W2 bằng đúng source K và role. Đọc lại source quantity/value, cost object, accounting document và dates. Không chờ settlement mới thu evidence này.

**Bước D — Xuất own.** Post O1 từ own stock. Kiểm K không đổi và K-LIAB không tăng lần nữa.

**Bước E — Quyết toán.** AP-K12 hiển thị nguồn, giới hạn S1, post và đọc lại. FI-K12 đối chiếu K-LIAB/AP; giữ W2 chưa settlement tại C1.

**Bước F — Kiểm kỳ.** Chụp C1 với cutoff rõ. Sau S2, so lại lịch sử posting tháng 6/tháng 7 để giải thích liability và AP khác kỳ.

**Bước G — Payment thử nếu được giao.** Kiểm P1 và clearing references. Không gọi payment proposal là paid.

**Bước H — Kết luận.** So expected/actual từng checkpoint, ghi PASS/FAIL/BLOCKED/NOT RUN và links/reference nội bộ của bộ evidence.

Bài không yêu cầu thực hiện trên production hoặc gửi statement cho supplier thật. Preview/test output đủ cho phần truyền thông nếu mục tiêu lab chỉ là xác minh nội dung.

### 15.4. Mẫu kết quả một checkpoint

~~~text
Case/branch:
Environment / release / app:
Actor:
PO và source references:
Observation timestamp:
Posting cutoff:

Stock K theo supplier/location:
Own quantity/value:
Consumption theo cost object:
K-LIAB debit/credit:
AP debit/credit và open/cleared:
Settlement sources included/excluded:
Payment status:

Expected:
Actual:
Difference:
Evidence:
PASS / FAIL / BLOCKED / NOT RUN:
Owner và bước xử lý:
~~~

“Đã chạy thành công” không thay được các dòng actual. Tối thiểu phải ghi quantity, amount, dates và tài khoản/chứng từ thuộc mục tiêu ca.

## 16. Chẩn đoán sai lệch

### 16.1. Tìm lớp sai trước khi đề nghị sửa

| Triệu chứng | Kiểm trước | Kết luận cần tránh |
|---|---|---|
| GR K tạo inventory/payable như PO thường | Item category, special stock, movement, localization | “Consignment luôn tạo AP lúc nhận” |
| Có rút vật lý nhưng K chưa giảm | Interface, posting status, error/reprocessing, source chứng từ | “Không có nghĩa vụ vì SAP chưa ghi” mà bỏ gap |
| K giảm nhưng supplier sai | Owner trên source, stock determination, mapping | “Tổng material đúng nên đạt” |
| W1 không tạo FI | Source thực sự là K hay own, value update, errors, app behavior | “Chờ settlement sẽ tự tạo hết” |
| W2 không có consumption | Đây là own transfer; kiểm inventory và liability | “Chưa tiêu dùng nên chưa phát sinh nghĩa vụ” |
| O1 làm K-LIAB tăng lần hai | Special stock/source và event có bị post trùng không | “Mỗi lần dùng vật tư đều nợ supplier thêm” |
| Amount withdrawal sai | Info record/category, validity, price unit, UoM, date | Đổi current price rồi coi chứng từ cũ đã sửa |
| Settlement không thấy nguồn | Selection dates, company/plant/supplier, consignment flag, settled status | Post invoice thủ công thay |
| Job completed nhưng còn nguồn chưa settlement | Item logs, tax/account/period errors, grouping | Cả job đã đạt theo title |
| K-LIAB không về 0 sau settlement | Nguồn còn lại, reversal, scope/currency/cutoff, account clearing | Clear tay toàn số dư để khớp |
| AP không có nhưng K-LIAB có | Chưa settlement hoặc lỗi settlement | Chưa tồn tại nghĩa vụ |
| AP có nhưng output lỗi | FI status và message status riêng | Chạy lại posting toàn bộ vì chưa gửi được |
| Net AP bằng 0 nhưng còn open items | Clearing status/reference | Đã clear chỉ vì cộng số bằng 0 |
| Report tháng 6 thay đổi khi chạy tháng 7 | Entry timestamp và late posting | Hệ thống làm mất lịch sử |
| Settlement/payment trùng | Source IDs, request/job retries, manual invoice khác | Xóa dòng report để che trùng |

### 16.2. Lỗi dữ liệu và lỗi đối chiếu

Một phép join giữa withdrawal, FI items, settlement và output có thể tạo nhiều dòng cho cùng source. Ví dụ W1 có hai output attempts; nếu report lặp value 2.000.000 theo mỗi output rồi cộng, sẽ thành 4.000.000 dù sổ đúng.

Cách kiểm:

1. Chọn grain từng bảng: source item, FI item, settlement document hoặc output event.
2. Tổng hợp từng nhóm đúng grain trước khi nối.
3. Giữ bridge nhiều nguồn–một settlement nếu có.
4. Đối chiếu document totals và source totals riêng.
5. Không sửa giao dịch nghiệp vụ để làm report lỗi “khớp”.

Các dòng tax, reconciliation account hoặc bank clearing cũng có thể làm document có nhiều line items. Đếm line items không phải đếm lần withdrawal hoặc supplier obligation.

### 16.3. Phân loại kết quả

- **PASS:** preconditions đủ, actual đạt expected và có bằng chứng đúng scope/cutoff.
- **FAIL:** điều kiện đủ nhưng hành vi hoặc số liệu khác expected.
- **BLOCKED:** chưa đủ điều kiện chạy/đánh giá, như thiếu approver/account/period/master cần thiết.
- **NOT RUN:** chưa thực hiện.

Nếu tiêu chí là “liability ghi tại withdrawal” mà ca chỉ chụp sau settlement, evidence chưa đủ để đánh PASS cho thời điểm phát sinh. Cần bổ sung checkpoint ngay sau W1/W2 hoặc truy posting/source dates đủ rõ.

### 16.4. Mẫu defect

~~~text
Title: [branch][checkpoint] Sai lệch quan sát được
Environment / release / app / actor:
Preconditions và stock/master:
Source documents:
Thao tác:
Expected quantity/value/date/account:
Actual quantity/value/date/account:
Settlement/payment status:
Impact:
Evidence:
Repeatability:
Owner:
~~~

Ví dụ: “K12 W2 — report AP tháng 6 bỏ 3.300.000 withdrawal chưa settlement” là lỗi báo cáo/kiểm soát nếu yêu cầu báo cáo bao gồm tổng nghĩa vụ. Không tự gọi đó là lỗi posting SAP khi K-LIAB đã được ghi đúng.
## 17. Ma trận kiểm thử đề xuất

Các dòng dưới đây là **kế hoạch kiểm**, không phải biên bản thực hiện. Chạy trong môi trường thử với dữ kiện đã map; giữ baseline hoặc clone độc lập cho các nhánh REV, RETURN-K, OWNER và LATE. Không cộng các nhánh độc lập vào case chính.

| ID | Tình huống | Expected trọng tâm | Bằng chứng |
|---|---|---|---|
| T01 | Xác minh material/supplier/info record trước R1 | Category/scope/validity/UoM đúng fixture | E-MASTER |
| T02 | Nhận R1 100 EA vào K | K tăng 100; không tạo inventory/liability do receipt K | E-GR, E-STOCK0, document flow |
| T03 | T1 chuyển 10 EA K01 sang K02, vẫn K | Tổng K100; owner giữ nguyên; không tạo payable | Source/target và stock |
| T04 | W1 direct issue 20 EA ngày 10/06 | Consumption 2.000.000; K-LIAB credit 2.000.000 | E-WD, E-FI-WD |
| T05 | Đọc AP ngay sau W1, trước settlement | AP 0 nhưng K-LIAB 2.000.000 | Posting/source và supplier items |
| T06 | W2 chuyển 30 EA sang own ngày 18/06 | INV 3.300.000; K-LIAB tăng 3.300.000 | E-WD, E-FI-WD |
| T07 | Kiểm W2 khi chưa có consumption | Liability đã phát sinh dù own 30 chưa dùng | Stock và FI tại checkpoint |
| T08 | O1 xuất 10 EA từ own | INV giảm 1.100.000; consumption tăng tương ứng; K-LIAB không tăng | Source own, FI |
| T09 | Display nguồn trước S1 | Nhận diện W1/W2 chưa settlement, tổng 5.300.000 | E-SET0 |
| T10 | S1 chỉ W1 | K-LIAB còn 3.300.000; AP 2.000.000 | Source links, E-SET1 |
| T11 | Chạy lại scope W1 trong tập chưa settlement | Không tạo thêm cùng principal payable | Logs, source status, AP |
| T12 | C1 cuối tháng trước S2 | K-LIAB 3.300.000 và AP 2.000.000, tổng 5.300.000 | E-CUTOFF, E-RECON |
| T13 | S2 tháng 7 cho W2 tháng 6 | K-LIAB 0; AP 5.300.000; không đổi dates/source của W2 | E-SET1, FI dates |
| T14 | P1 thanh toán 2.000.000 | AP còn 3.300.000; không đổi stock/consumption | E-PAY và clearing |
| T15 | Giá hai phía ngày 16/06 | 100.000 trước mốc,110.000 sau mốc theo fixture | Conditions và source amounts |
| T16 | Price unit 10 EA trong clone riêng | Chuẩn hóa đúng giá trên 1 EA trước tính | Info record, quantity/value |
| T17 | Thiếu điều kiện giá hợp lệ | Không đánh PASS bằng amount ước đoán; ghi lỗi/blocker thực tế | Message, unchanged/readback |
| T18 | OWNER rút 10 EA từ supplier A | A còn 40; B còn 50; liability 1.000.000 cho A | Supplier source và balances |
| T19 | Source ghi nhầm supplier B | Phát hiện sai owner dù tổng quantity đúng | E-WD, settlement source |
| T20 | REV-BEFORE đảo toàn transfer 30 | K100/own 0; K-LIAB net 0; AP 0; giữ history | E-CORR |
| T21 | REV-AFTER đảo source đã settlement | Tách reversal nguồn, credit settlement và FI clearing | E-CORR, supplier items |
| T22 | RETURN-K trả 15 EA chưa rút | K85; không tạo credit AP giả | Return source và balances |
| T23 | LATE tại snapshot 30/06 trước entry | Có gap nguồn kho–SAP; chưa có posting | E-CUTOFF, source event |
| T24 | LATE sau entry 01/07 posting 30/06 | 20 EA/2.200.000 trong kỳ 6, entry tháng 7 | Dates và FI |
| T25 | Backflush confirmation có goods movement lỗi | Không coi confirmation là withdrawal đã post | Confirmation/error/material docs |
| T26 | Settlement item lỗi trong job có item thành công | Kết quả từng nguồn rõ; retry không trùng | Item logs/readback |
| T27 | Output settlement lỗi nhưng FI đã post | Không post lại principal chỉ do lỗi gửi | FI status và output status |
| T28 | Settlement rerun sau reversal hợp lệ | Chỉ correction source mới được xử lý đúng value | Original/reversal/credit links |
| T29 | Report join nhiều output/FI rows | Không nhân quantity/value theo số dòng join | Grain và source totals |
| T30 | User chỉ có quyền xem thử post withdrawal/settlement | Không vượt quyền được thiết kế | Actor, message, no unintended post |
| T31 | Material S với giá chuẩn khác consignment | Liability đúng; debit split/chênh lệch theo configuration | Valuation/account mapping |
| T32 | Nhánh thuế được chuẩn bị riêng | Net/tax/gross đúng nguồn tax và scope | Tax source, FI, settlement |
| T33 | Stock K blocked/quality nhưng cần issue | Tuân thủ restrictions; không đổi sang own để vượt lỗi | Stock type, app/messages |
| T34 | Supplier gửi invoice cho phần đã settlement | Phát hiện nguy cơ trùng; xử lý theo quy trình được hỗ trợ | Source comparison/AP records |

Ở T17/T30/T33, expected chi tiết về message code phụ thuộc thiết kế tenant. Chốt yêu cầu trước khi chạy: giao dịch nào phải bị ngăn, dữ liệu nào phải giữ nguyên, actor nào chịu trách nhiệm. Không bịa một error number chung cho mọi release.

Nếu môi trường không hỗ trợ một biến thể, ghi rõ phạm vi chưa kiểm hoặc gap yêu cầu. Không thay T21 bằng một invoice thông thường để có nút cancel dễ dùng hơn; bản chất source đã khác.

## 18. Bài tập tự thực hành bằng số liệu

### 18.1. Quy ước

Các câu A–H **độc lập**. Mỗi câu tự có dữ kiện; không nối các câu thành một chuỗi.

Trừ khi đề nói khác:

- Currency VND, UoM EA, giá cho 1 EA.
- Không tax, FX, freight, discount hoặc payment.
- Không số dư liability/AP đầu kỳ.
- Material dùng fixture V phù hợp với bút toán minh họa.
- Tất cả receipt đều vào K của đúng supplier, không định giá receipt.
- “Settlement value” trong đề là principal không thuế.
- Không có reversal/return hay giao dịch khác ngoài câu hỏi.
- Chứng từ đã được post thành công, trừ câu H nói về posting trễ.
- Cần nêu cả quantity, value, tài khoản nghĩa vụ và mốc thời gian; không chỉ ghi đáp số tiền.

### 18.2. Đề bài

**A — Nhận rồi rút một phần.** Ngày 01/08 nhận 100 EA K. Giá hợp lệ 80.000/EA. Ngày 05/08 rút trực tiếp 25 EA cho cost center. Đến hết 05/08 chưa settlement. Tính K còn lại, consumption, K-LIAB và AP. Nghĩa vụ bắt đầu từ receipt hay withdrawal?

**B — Chưa tiêu hao nhưng đã own.** Nhận 100 EA K. Ngày 10/08 chuyển 40 EA sang own với giá 90.000/EA. Chưa xuất dùng và chưa settlement. Tính quantity/value own, K còn lại và liability. Có thể nói chưa phát sinh nghĩa vụ vì chưa đưa vào sản xuất không?

**C — Own issue sau transfer.** Bắt đầu độc lập bằng receipt 100 EA K, sau đó transfer 40 EA sang own giá 90.000/EA. Xuất 15 EA từ own cho cost center; không có own stock khác. Chưa settlement. Tính K, own, inventory, consumption và K-LIAB. Giao dịch own issue có tạo thêm liability không?

**D — Giá đổi giữa hai lần rút.** Nhận 100 EA K ngày 01/08. Giá 80.000 đến hết 15/08,90.000 từ 16/08. Rút trực tiếp 20 EA ngày 10/08 và 30 EA ngày 20/08. Settlement toàn bộ hai lần ngày 02/09. Tính từng withdrawal, tổng settlement và K còn. Có được lấy 50 EA × 90.000 cho cả hai lần không?

**E — Settlement một phần.** Nhận 100 EA K; rút trực tiếp 20 EA giá 80.000 và transfer 30 EA sang own giá 90.000. Chỉ settlement withdrawal 20 EA. Không own issue/payment. Tính K-LIAB còn, AP, tổng principal chưa thanh toán và own value. Nếu report AP chỉ hiện 1.600.000, report đó đã cho biết toàn nghĩa vụ chưa?

**F — Hai supplier.** Tồn K ban đầu của A là 40 EA giá 100.000; của B là 60 EA giá 120.000. Rút 10 EA từ A và 5 EA từ B. Tính K còn theo owner và liability theo nguồn. Một settlement tổng 1.600.000 không có source supplier có đủ chứng minh đúng owner không?

**G — Đảo trước settlement.** Nhận 100 EA K. Transfer 20 EA sang own giá 100.000, sau đó phát hiện nhập nhầm và đảo đầy đủ theo reference. Chưa có own issue, settlement hoặc payment. Tính K, own, K-LIAB/AP sau đảo; cần giữ evidence gì dù net bằng 0?

**H — Cutoff và entry.** Kho rút 10 EA K thực tế lúc 16:00 ngày 31/08, giá 100.000. Interface chỉ ghi thành công 09:00 ngày 01/09 với posting date 31/08 theo quy trình kỳ được phép. So kết quả ở snapshot 23:00 ngày 31/08 và báo cáo chạy lại 10:00 ngày 01/09 lọc posting date đến 31/08. Ngày entry và posting có cần bị sửa thành cùng ngày không?

### 18.3. Phần tự đối chiếu

Dừng trước bảng nếu muốn tự tính.

| Câu | Checkpoint quantity/value | Kết luận |
|---|---|---|
| A | K 75 EA; consumption 2.000.000; K-LIAB credit 2.000.000; AP 0 | Nghĩa vụ ký gửi từ ngày 05/08 khi withdrawal, không từ receipt 01/08 trong fixture |
| B | K 60 EA; own 40 EA/value 3.600.000; K-LIAB credit 3.600.000; AP 0 | Đã phát sinh liability tại transfer dù chưa tiêu dùng |
| C | K 60 EA; own 25 EA/value 2.250.000; consumption 1.350.000; K-LIAB credit 3.600.000 | Own issue không tạo lần nợ K mới |
| D | Lần 1:1.600.000; lần 2:2.700.000; tổng 4.300.000; K 50 EA | Không định lại toàn 50 EA theo giá mới nhất; cách tính 4.500.000 sai fixture |
| E | K 50 EA; own 30 EA/value 2.700.000; K-LIAB 2.700.000; AP 1.600.000; tổng 4.300.000 | AP chỉ phản ánh phần đã settlement, chưa gồm toàn bộ nghĩa vụ |
| F | A còn 30 EA/liability 1.000.000; B còn 55 EA/liability 600.000; tổng 1.600.000 | Tổng đúng chưa đủ; cần owner/source mapping |
| G | K 100 EA; own 0; K-LIAB net 0; AP 0 | Giữ original, reversal, quantity/value và dates/reference |
| H | Snapshot đầu chưa có posting; báo cáo sau có 10 EA/1.000.000 ở kỳ 8, entry kỳ 9 | Giữ hai mốc và bridge late posting; không sửa ngày để che độ trễ |

Riêng câu E, transfer là **30 EA × 90.000 = 2.700.000**, nên own quantity 30 EA và own value 2.700.000. Giữ dữ kiện từng câu độc lập, không lấy lượng 40 EA của câu B/C áp vào câu E.

Tự đối chiếu E theo bút toán:

~~~text
Direct issue 20 × 80.000:
  Nợ consumption 1.600.000 / Có K-LIAB 1.600.000.

Own transfer 30 × 90.000:
  Nợ inventory 2.700.000 / Có K-LIAB 2.700.000.

Settlement chỉ direct issue:
  Nợ K-LIAB 1.600.000 / Có AP 1.600.000.

Cuối:
  K 50 EA; own 30 EA.
  Inventory 2.700.000; consumption 1.600.000.
  K-LIAB credit 2.700.000; AP credit 1.600.000.
  Tổng principal chưa trả 4.300.000.
~~~

Khi một bảng đối chiếu không khớp dữ kiện, quay lại từng quantity × price và source scope trước khi đề nghị sửa chứng từ. Kiểm cả lỗi sao chép giữa ca độc lập, không chỉ nhìn tổng có vẻ hợp lý.

### 18.4. Câu hỏi giải thích không dùng số

1. Vì sao chỉ kiểm supplier open items sẽ bỏ sót phần withdrawal chưa settlement?
2. Vì sao cùng một kiện hàng vẫn ở K01 nhưng chuyển K sang own lại tạo liability?
3. Vì sao settlement không được tính là một lần consumption mới?
4. Vì sao owner supplier cần nằm trong khóa của report?
5. Vì sao “net bằng 0” chưa đủ chứng minh history và clearing đã đúng?
6. Vì sao đổi current info price chưa chứng minh withdrawal cũ đã sửa?
7. Vì sao confirmation sản xuất thành công chưa đủ khi backflush goods movement lỗi?
8. Vì sao báo cáo chạy sau có thể thấy thêm posting kỳ cũ?

Hướng trả lời: nối sự kiện nghiệp vụ với source document, accounting posting, settlement status và cutoff. Tránh chỉ nhắc tên transaction; cần giải thích tên transaction đó chứng minh phần nào của chuỗi.

## 19. Tiêu chí nghiệm thu thực hành

### 19.1. Điều kiện đạt mục tiêu thời điểm phát sinh

Một ca đủ bằng chứng khi:

1. Receipt được xác định đúng là K, đúng supplier và không định giá trong fixture.
2. Có checkpoint trước withdrawal với K-LIAB/AP đầu kỳ được biết.
3. Withdrawal/own transfer có source lượng, giá, ngày và owner đúng.
4. Chứng từ kế toán ở bước withdrawal/transfer thể hiện liability theo expected.
5. AP trước/sau settlement được đọc riêng; không dùng AP 0 để phủ định K-LIAB.
6. Settlement liên kết đúng nguồn, không tạo thêm stock/consumption hoặc principal trùng.
7. Payment/clearing được phân biệt với settlement nếu nằm trong scope.
8. Các phép tổng hợp giữ cùng currency, UoM, owner, posting cutoff và extraction time.
9. Reversal/return/late posting có bridge riêng nếu xảy ra.
10. Kết luận nêu rõ PASS/FAIL/BLOCKED/NOT RUN và không tuyên bố đã kiểm phần chưa chạy.

Nếu thiếu checkpoint thời gian nhưng đã có document dates/source links đầy đủ, người kiểm cần đánh giá liệu chứng cứ lịch sử đủ để kết luận hay phải chạy lại clone. Không tự điền lại ảnh “trước” bằng cách sửa số trên file export.

### 19.2. Những phát biểu phải sửa khi bàn giao

| Phát biểu mơ hồ/sai trong fixture | Cách ghi đủ nghĩa |
|---|---|
| “Nhận 100 EA nên nợ 10 triệu” | Receipt K tăng lượng; liability được kiểm tại các withdrawal/transfer thực tế |
| “Chưa invoice nên chưa có nợ” | Chưa có AP settlement, nhưng K-LIAB đã có bao nhiêu |
| “Chưa dùng nên chưa phải trả” | Xác định đã chuyển K sang own chưa; nếu rồi, liability đã phát sinh |
| “Đã MRKO nên đã trả tiền” | Đã settlement; payment/clearing còn ở trạng thái nào |
| “Tháng 7 mới nợ vì tháng 7 mới settlement” | Withdrawal kỳ 6 tạo K-LIAB; settlement kỳ 7 chuyển sang AP |
| “Tổng bằng 0 nên xong” | Net 0, đồng thời kiểm source/reversal và clearing status |
| “Bảng kê supplier đúng tổng” | Thêm mapping supplier/material/source và từng price/date |
| “Job completed” | Ghi item nào thành công, item nào lỗi và balances đọc lại |

Không cần mọi bước đều tạo FI document. T1 nội bộ vẫn K không được tạo một FI posting giả chỉ để gói bằng chứng trông “đầy đủ”.

### 19.3. Mẫu bàn giao MM–FI–AP

~~~text
Case/branch và mục tiêu:
Environment / release / app:
Company / plant / supplier / material:
Master và price validity:
Posting cutoff:
Extraction timestamp:

Receipts vào K:
Direct withdrawals từ K:
Transfers K sang own:
Own issues sau đó:
Returns/reversals:
K cuối theo owner/location:
Own cuối quantity/value:
Consumption theo cost object:

K-LIAB opening / increases / decreases / closing:
Settlement sources và documents:
AP opening / settlement / credit / payment / closing:
Open/cleared status:
Due date/payment block trong scope:
Output/statement test status:

Expected:
Actual:
Difference và nguyên nhân:
Evidence references:
PASS / FAIL / BLOCKED / NOT RUN:
Owner và việc còn lại:
~~~

MM/kho chịu trách nhiệm giải thích nguồn và lượng; buyer/master owner giải thích điều kiện giá; FI/AP giải thích liability, payable và clearing; controlling giải thích cost object/consumption. Phân công này không thay thế role authorization của tenant, nhưng giúp tránh để một nhóm kết luận cả chuỗi chỉ từ màn hình của mình.

## 20. Tài liệu tham khảo và giới hạn áp dụng

Các nguồn dưới đây mô tả supplier consignment và settlement theo phạm vi sản phẩm của từng trang. Khi thực hành, chọn đúng deployment/release và kiểm tài liệu app/API tương ứng.

- [Settling Consignment Liabilities — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/c661bd534f22b44ce10000000a174cb4.html?version=6.18.latest): mốc tạo nghĩa vụ và quyết toán định kỳ.
- [Posting: Consignment and Pipeline Settlement — SAP Help](https://help.sap.com/docs/PRODUCT_ID/af9ef57f504840d2b81be8667206d485/6d6fb6531de6b64ce10000000a174cb4.html): dòng giá trị withdrawal–liability–vendor account.
- [Transfer Posting: From Consignment to Company-Owned Stock — SAP Help](https://help.sap.com/docs/SAP_ERP/c587d5cadece40a285ce9a6d4a2a4908/a65eb6531de6b64ce10000000a174cb4.html): giá trị transfer và ảnh hưởng price control.
- [Transferring Consignment Material Into Own Stock — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/c361bd534f22b44ce10000000a174cb4.html?version=6.18.latest): ví dụ chuyển K sang own.
- [Outlining Supplier Consignment — SAP Learning](https://learning.sap.com/courses/detailing-subcontracting-and-supplier-consignment/outlining-supplier-consignment_be5a11cc-76d2-4d91-be31-685dea6faa6a): PO Consignment, receipt không định giá và stock theo supplier.
- [Exploring the Supplier Consignment (2LG) Scenario — SAP Learning](https://learning.sap.com/courses/handling-special-stocks-and-physical-inventory-in-sap-s-4hana-cloud-public-edition/exploring-the-supplier-consignment-2lg-scenario_f7d023c2-e7c4-4af1-aaed-084fd946e5fa): giá info record tại withdrawal/transfer và luồng settlement.
- [Carrying out Supplier Consignment Solution Process — SAP Learning](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/carrying-out-supplier-consignment-solution-process_c554392e-3ea6-4018-8a44-fe22c83239b6): ứng dụng stock, goods movement và document flow.
- [Performing the Process of Vendor Consignment — SAP Learning](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/performing-the-process-of-vendor-consignment): xem nguồn đã/chưa settlement và tiêu chí chọn.
- [Executing Supplier Consignment and Invoicing Plan Settlements — SAP Learning](https://learning.sap.com/courses/exploring-foundations-of-logistics-invoice-verification-in-sap-s-4hana-cloud-private-edition/executing-supplier-consignment-and-invoicing-plan-settlements): master tổ chức và info record cho settlement.
- [KBA 3458468 — Wrong tax code during Consignment Settlement](https://userapps.support.sap.com/sap/support/knowledge/en/3458468): ví dụ ưu tiên nguồn tax code trong Public Cloud.
- [KBA 3762417 — Cannot Use Manage Supplier Invoices to Settle Consignment Consumption](https://userapps.support.sap.com/sap/support/knowledge/en/3762417): công cụ settlement được hỗ trợ trong Public Cloud.
- [Reversal of the consignment invoice — SAP Support answer](https://community.sap.com/t5/enterprise-resource-planning-q-a/reversal-of-the-consignment-invoice/qaq-p/13678849): hướng xử lý reversal nguồn và credit settlement; kiểm quy trình/Note áp dụng trước khi làm.

Số liệu K12, cách chia S1/S2, mã vai trò và bộ kiểm trong bài là fixture học tập. Kết quả tenant phải được xác nhận bằng readback và chứng từ thực tế; tài liệu tham khảo không thay cho bằng chứng một giao dịch đã được post, settlement hoặc thanh toán.
